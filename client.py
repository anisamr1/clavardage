"""Client en ligne de commande pour le protocole CLAVARDAGE/1."""

import argparse
import os
import socket
import ssl
import threading
import time

from protocole import ErreurProtocole, LecteurLignes, decoder, encoder

DELAI_CONNEXION = 5
TENTATIVES_RECONNEXION = 3
PAUSE_RECONNEXION = 1.0

AIDE_TEXTE = """Commandes disponibles :
  <texte>            Envoyer un message public à tout le monde
  /msg PSEUDO texte  Envoyer un message privé à PSEUDO
  /liste             Afficher la liste des personnes connectées
  /aide              Afficher cette aide
  /quitter           Quitter proprement le salon"""


def interpreter_saisie(ligne):
    """Transforme une ligne saisie en message du protocole (ou commande locale)."""
    if ligne is None:
        return None
    texte = ligne.strip()
    if not texte:
        return None

    if texte.startswith("/"):
        parties = texte.split(maxsplit=2)
        commande = parties[0].lower()

        if commande == "/aide":
            if len(parties) > 1:
                raise ValueError("Usage : /aide")
            return {"type": "aide"}

        if commande == "/liste":
            if len(parties) > 1:
                raise ValueError("Usage : /liste")
            return {"type": "liste"}

        if commande == "/quitter":
            if len(parties) > 1:
                raise ValueError("Usage : /quitter")
            return {"type": "quitter"}

        if commande == "/msg":
            if len(parties) < 3 or not parties[1].strip() or not parties[2].strip():
                raise ValueError("Usage : /msg PSEUDO texte")
            return {"type": "prive", "a": parties[1].strip(), "texte": parties[2]}

        raise ValueError(f"Commande inconnue : {parties[0]}. Tapez /aide.")

    return {"type": "message", "texte": texte}


def formater(message, moi=None):
    """Transforme un message reçu du serveur en texte lisible (ou None)."""
    if not isinstance(message, dict):
        return None

    type_ = message.get("type")
    heure = message.get("heure", "--:--")

    if type_ == "message":
        de = message.get("de", "?")
        texte = message.get("texte", "")
        return f"[{heure}] {de} : {texte}"

    if type_ == "prive":
        de = message.get("de", "?")
        a = message.get("a", "?")
        texte = message.get("texte", "")
        if moi and de.lower() == moi.lower() and a.lower() != moi.lower():
            return f"[{heure}] (privé à {a}) {texte}"
        return f"[{heure}] (privé de {de}) {texte}"

    if type_ == "info":
        texte = message.get("texte", "")
        return f"* {texte}" if texte else None

    if type_ == "liste":
        pseudos = message.get("pseudos", [])
        return "Connectés : " + (", ".join(pseudos) if pseudos else "(aucun)")

    if type_ == "erreur":
        code = message.get("code", "?")
        texte = message.get("message", "erreur")
        return f"! Erreur {code} : {texte}"

    if type_ == "bienvenue":
        pseudo = message.get("pseudo", moi or "")
        return f"Bienvenue {pseudo}."

    if type_ == "au_revoir":
        return "Déconnexion effectuée."

    return None


class ClientClavardage:
    """Client TCP/TLS avec fil de réception et reconnexion bornée."""

    def __init__(
        self,
        hote,
        port,
        pseudo,
        jeton=None,
        tls=False,
        cafile=None,
        sortie=print,
    ):
        self.hote = hote
        self.port = port
        self.pseudo = pseudo
        self.jeton = jeton
        self.tls = tls
        self.cafile = cafile
        self.sortie = sortie
        self.sock = None
        self.flux = None
        self.ferme = threading.Event()
        self._verrou_envoi = threading.Lock()
        self._thread_reception = None

    def messages(self, lecteur):
        """Générateur produisant les messages du serveur au fur et à mesure."""
        while True:
            donnees = self.sock.recv(4096)
            if not donnees:
                return
            for ligne in lecteur.ajouter(donnees):
                yield decoder(ligne)

    def envoyer(self, message):
        """Encode et envoie un message JSON sur le socket."""
        if self.sock is None:
            raise OSError("socket non connecté")
        paquet = encoder(message)
        with self._verrou_envoi:
            self.sock.sendall(paquet)

    def connecter(self):
        """Ouvre la connexion, envoie 'login' et attend la réponse."""
        sock = socket.create_connection((self.hote, self.port), timeout=DELAI_CONNEXION)
        try:
            if self.tls:
                contexte = ssl.create_default_context(cafile=self.cafile)
                sock = contexte.wrap_socket(sock, server_hostname=self.hote)

            self.sock = sock
            lecteur = LecteurLignes()
            self.flux = self.messages(lecteur)

            login_msg = {"type": "login", "pseudo": self.pseudo}
            if self.jeton:
                login_msg["jeton"] = self.jeton

            self.envoyer(login_msg)
            reponse = next(self.flux, None)
            if reponse is None:
                raise ConnectionError("le serveur a fermé la connexion")
            if reponse.get("type") == "erreur":
                raise ConnectionError(
                    f"connexion refusée ({reponse.get('code')}) : {reponse.get('message')}"
                )

            sock.settimeout(None)
            self.sortie(
                f"Connecté en tant que {self.pseudo}. Tapez /aide pour la liste des commandes."
            )
        except Exception:
            try:
                sock.close()
            except OSError:
                pass
            self.sock = None
            raise

    def demarrer_reception(self):
        """Démarre le fil de réception en arrière-plan."""
        if self._thread_reception and self._thread_reception.is_alive():
            return
        self._thread_reception = threading.Thread(target=self._reception, daemon=True)
        self._thread_reception.start()

    def reconnecter(self):
        """Tente de se reconnecter un nombre borné de fois."""
        for tentative in range(1, TENTATIVES_RECONNEXION + 1):
            if self.ferme.is_set():
                return False
            self.sortie(
                f"Tentative de reconnexion {tentative}/{TENTATIVES_RECONNEXION}..."
            )
            try:
                self.connecter()
                return True
            except OSError:
                if tentative < TENTATIVES_RECONNEXION:
                    time.sleep(PAUSE_RECONNEXION)
        return False

    def _reception(self):
        """Boucle du fil de réception."""
        try:
            while not self.ferme.is_set():
                try:
                    for message in self.flux:
                        if self.ferme.is_set():
                            return
                        if message.get("type") == "au_revoir":
                            texte = formater(message, self.pseudo)
                            if texte:
                                self.sortie(texte)
                            self.ferme.set()
                            return
                        texte = formater(message, self.pseudo)
                        if texte:
                            self.sortie(texte)

                    if self.ferme.is_set():
                        return
                    self.sortie("Connexion perdue avec le serveur.")
                    if not self.reconnecter():
                        self.sortie("Impossible de se reconnecter au serveur.")
                        self.ferme.set()
                        return
                except (OSError, ErreurProtocole):
                    if self.ferme.is_set():
                        return
                    self.sortie("Connexion perdue avec le serveur.")
                    if not self.reconnecter():
                        self.sortie("Impossible de se reconnecter au serveur.")
                        self.ferme.set()
                        return
        finally:
            pass

    def fermer(self):
        """Ferme proprement le client et son socket."""
        self.ferme.set()
        if self.sock is not None:
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                self.sock.close()
            except OSError:
                pass
            self.sock = None

    def boucle_saisie(self):
        """Boucle principale de saisie utilisateur."""
        self.sortie(AIDE_TEXTE)
        try:
            while not self.ferme.is_set():
                try:
                    ligne = input("> ")
                except EOFError:
                    break
                except KeyboardInterrupt:
                    self.sortie("\nInterruption clavier (Ctrl+C).")
                    try:
                        self.envoyer({"type": "quitter"})
                    except OSError:
                        pass
                    break

                if self.ferme.is_set():
                    break

                try:
                    action = interpreter_saisie(ligne)
                except ValueError as err:
                    self.sortie(f"! {err}")
                    continue

                if action is None:
                    continue

                if action.get("type") == "aide":
                    self.sortie(AIDE_TEXTE)
                    continue

                try:
                    self.envoyer(action)
                except OSError:
                    self.sortie("! Impossible d'envoyer le message (réseau indisponible).")
                    continue

                if action.get("type") == "quitter":
                    self.ferme.wait(timeout=1.5)
                    break
        finally:
            self.fermer()


def main():
    parseur = argparse.ArgumentParser(description="Client de clavardage CLAVARDAGE/1")
    parseur.add_argument("--hote", default="127.0.0.1")
    parseur.add_argument("--port", type=int, default=5000)
    parseur.add_argument("--pseudo", required=True)
    parseur.add_argument("--tls", action="store_true", help="activer TLS")
    parseur.add_argument("--cafile", help="fichier CA / certificat serveur (PEM)")
    args = parseur.parse_args()

    jeton = os.environ.get("CLAVARDAGE_JETON")
    client = ClientClavardage(
        hote=args.hote,
        port=args.port,
        pseudo=args.pseudo,
        jeton=jeton,
        tls=args.tls,
        cafile=args.cafile,
    )
    try:
        client.connecter()
    except OSError as err:
        print(f"! Connexion impossible : {err}")
        return

    client.demarrer_reception()
    client.boucle_saisie()


if __name__ == "__main__":
    main()
