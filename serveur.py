"""Serveur de clavardage CLAVARDAGE/1 : TCP/TLS, JSON par ligne, multi-clients."""

import argparse
import hmac
import logging
import os
import socket
import ssl
import sys
import threading
from datetime import datetime

from protocole import (
    DELAI_DEPASSE,
    ERREUR_INTERNE,
    INTROUVABLE,
    JETON_INVALIDE,
    MAL_FORME,
    NON_CONNECTE,
    PSEUDO_PRIS,
    ErreurProtocole,
    LecteurLignes,
    decoder,
    encoder,
    valider_pseudo,
    valider_texte,
)

journal = logging.getLogger("serveur")

DELAI_INACTIVITE = 300
DELAI_HANDSHAKE = 10


def heure():
    """Retourne l'heure courante au format HH:MM."""
    return datetime.now().strftime("%H:%M")


def construire_contexte_tls(certificat, cle):
    """Construit un contexte TLS serveur (TLS 1.2 minimum)."""
    contexte = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    contexte.minimum_version = ssl.TLSVersion.TLSv1_2
    contexte.load_cert_chain(certificat, cle)
    return contexte


class Client:
    """Un client connecté : son socket, son adresse, son pseudo et son verrou d'envoi."""

    def __init__(self, sock, adresse):
        self.sock = sock
        self.adresse = adresse
        self.pseudo = None
        self._verrou_envoi = threading.Lock()

    def envoyer(self, message):
        donnees = encoder(message)
        with self._verrou_envoi:
            self.sock.sendall(donnees)


class Salon:
    """Registre des clients connectés, protégé par un verrou."""

    def __init__(self):
        self._verrou = threading.Lock()
        self._clients = {}  # pseudo en minuscules -> Client

    def ajouter(self, client, pseudo):
        cle = pseudo.lower()
        with self._verrou:
            if cle in self._clients:
                return False
            self._clients[cle] = client
            client.pseudo = pseudo
            return True

    def retirer(self, client):
        if client.pseudo is None:
            return False
        with self._verrou:
            return self._clients.pop(client.pseudo.lower(), None) is not None

    def obtenir(self, pseudo):
        with self._verrou:
            return self._clients.get(pseudo.lower())

    def pseudos(self):
        with self._verrou:
            return sorted(c.pseudo for c in self._clients.values())

    def tous(self):
        with self._verrou:
            return list(self._clients.values())

    def diffuser(self, message):
        """Envoie à tous hors du verrou du salon."""
        for client in self.tous():
            try:
                client.envoyer(message)
            except OSError:
                journal.info("Envoi impossible vers %s (client parti ?)", client.pseudo)


class Serveur:
    """Serveur TCP/TLS multi-clients pour CLAVARDAGE/1."""

    def __init__(self, hote="127.0.0.1", port=5000, jeton=None, contexte_tls=None):
        self.hote = hote
        self.port_demande = port
        self.port = port
        self.jeton = jeton
        self.contexte_tls = contexte_tls
        self.salon = Salon()
        self._arret = threading.Event()
        self._ecoute = None
        self._thread = None

    def demarrer(self):
        self._ecoute = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if sys.platform != "win32":
            self._ecoute.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._ecoute.bind((self.hote, self.port_demande))
        self.port = self._ecoute.getsockname()[1]
        self._ecoute.listen()
        self._ecoute.settimeout(0.5)
        self._thread = threading.Thread(target=self._boucle_accept, daemon=True)
        self._thread.start()
        journal.info(
            "Serveur en écoute sur %s:%s (TLS: %s)",
            self.hote,
            self.port,
            "oui" if self.contexte_tls else "non",
        )

    def arreter(self):
        self._arret.set()
        if self._thread:
            self._thread.join(timeout=2)
        for client in self.salon.tous():
            try:
                client.sock.shutdown(socket.SHUT_RDWR)
                client.sock.close()
            except OSError:
                pass
        if self._ecoute:
            try:
                self._ecoute.close()
            except OSError:
                pass
        journal.info("Serveur arrêté")

    def _boucle_accept(self):
        while not self._arret.is_set():
            try:
                sock, adresse = self._ecoute.accept()
            except TimeoutError:
                continue
            except OSError:
                break
            threading.Thread(
                target=self._servir, args=(sock, adresse), daemon=True
            ).start()

    def _servir(self, sock, adresse):
        client = Client(sock, adresse)
        journal.info("Connexion de %s:%s", *adresse[:2])
        try:
            sock.settimeout(DELAI_HANDSHAKE)
            if self.contexte_tls:
                sock = self.contexte_tls.wrap_socket(sock, server_side=True)
                client.sock = sock
            sock.settimeout(DELAI_INACTIVITE)
            self._boucle_client(client)
        except ssl.SSLError as erreur:
            journal.warning("TLS refusé pour %s : %s", adresse[0], erreur.reason)
        except (ConnectionError, TimeoutError, OSError) as erreur:
            journal.info(
                "Connexion interrompue (%s) : %s",
                client.pseudo or adresse[0],
                type(erreur).__name__,
            )
        except Exception:
            journal.exception("Erreur interne")
            self._erreur(client, ERREUR_INTERNE, "erreur interne du serveur")
        finally:
            if self.salon.retirer(client):
                journal.info("%s a quitté le salon", client.pseudo)
                self.salon.diffuser(
                    {"type": "info", "texte": f"{client.pseudo} a quitté le salon"}
                )
            try:
                client.sock.close()
            except OSError:
                pass

    def _boucle_client(self, client):
        lecteur = LecteurLignes()
        while not self._arret.is_set():
            try:
                donnees = client.sock.recv(4096)
            except TimeoutError:
                self._erreur(client, DELAI_DEPASSE, "délai d'inactivité dépassé")
                return

            if not donnees:
                return

            try:
                lignes = lecteur.ajouter(donnees)
            except ErreurProtocole as erreur:
                self._erreur(client, erreur.code, erreur.message)
                return

            for ligne in lignes:
                try:
                    if not self._traiter(client, decoder(ligne)):
                        return
                except ErreurProtocole as erreur:
                    self._erreur(client, erreur.code, erreur.message)

    def _erreur(self, client, code, message):
        try:
            client.envoyer({"type": "erreur", "code": code, "message": message})
        except OSError:
            pass

    def _login(self, client, msg):
        if client.pseudo is not None:
            raise ErreurProtocole(MAL_FORME, "déjà connecté")

        pseudo = valider_pseudo(msg.get("pseudo"))

        if self.jeton is not None:
            recu = str(msg.get("jeton", "")).encode("utf-8")
            if not hmac.compare_digest(recu, self.jeton.encode("utf-8")):
                journal.warning("Jeton invalide depuis %s", client.adresse[0])
                raise ErreurProtocole(JETON_INVALIDE, "jeton d'accès invalide")

        if not self.salon.ajouter(client, pseudo):
            raise ErreurProtocole(PSEUDO_PRIS, "pseudo déjà utilisé")

        journal.info("%s a rejoint le salon", pseudo)
        client.envoyer({"type": "bienvenue", "pseudo": pseudo})
        self.salon.diffuser({"type": "info", "texte": f"{pseudo} a rejoint le salon"})

    def _prive(self, client, msg):
        texte = valider_texte(msg.get("texte"))
        dest_nom = msg.get("a")
        if not isinstance(dest_nom, str) or not dest_nom.strip():
            raise ErreurProtocole(MAL_FORME, "destinataire manquant")

        destinataire = self.salon.obtenir(dest_nom.strip())
        if destinataire is None:
            raise ErreurProtocole(INTROUVABLE, "destinataire introuvable")

        paquet = {
            "type": "prive",
            "de": client.pseudo,
            "a": destinataire.pseudo,
            "texte": texte,
            "heure": heure(),
        }
        destinataire.envoyer(paquet)
        if destinataire is not client:
            client.envoyer(paquet)

    def _traiter(self, client, msg):
        """Traite un message. Retourne False si la connexion doit se terminer."""
        type_ = msg.get("type")

        if type_ == "login":
            self._login(client, msg)
        elif client.pseudo is None:
            raise ErreurProtocole(
                NON_CONNECTE, "connexion requise : envoyez d'abord 'login'"
            )
        elif type_ == "message":
            texte = valider_texte(msg.get("texte"))
            self.salon.diffuser(
                {
                    "type": "message",
                    "de": client.pseudo,
                    "texte": texte,
                    "heure": heure(),
                }
            )
        elif type_ == "prive":
            self._prive(client, msg)
        elif type_ == "liste":
            client.envoyer({"type": "liste", "pseudos": self.salon.pseudos()})
        elif type_ == "quitter":
            client.envoyer({"type": "au_revoir"})
            return False
        else:
            raise ErreurProtocole(MAL_FORME, f"type inconnu : {str(type_)[:30]}")

        return True


def main():
    parseur = argparse.ArgumentParser(description="Serveur de clavardage CLAVARDAGE/1")
    parseur.add_argument("--hote", default="127.0.0.1")
    parseur.add_argument("--port", type=int, default=5000)
    parseur.add_argument("--cert", help="certificat TLS (PEM)")
    parseur.add_argument("--cle", help="clé privée TLS (PEM)")
    args = parseur.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler("serveur.log", encoding="utf-8"),
        ],
    )

    jeton = os.environ.get("CLAVARDAGE_JETON")
    contexte = (
        construire_contexte_tls(args.cert, args.cle)
        if args.cert and args.cle
        else None
    )

    serveur = Serveur(args.hote, args.port, jeton, contexte)
    serveur.demarrer()
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        serveur.arreter()


if __name__ == "__main__":
    main()
