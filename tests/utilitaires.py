"""Outils de test : client brut TCP/TLS et attente avec délai."""

import socket
import ssl
import time

from protocole import LecteurLignes, decoder, encoder


class ClientBrut:
    """Client minimal parlant directement le protocole CLAVARDAGE/1."""

    def __init__(self, port, hote="127.0.0.1", tls=False, cafile=None, timeout=3.0):
        sock = socket.create_connection((hote, port), timeout=timeout)
        if tls:
            ctx = ssl.create_default_context(cafile=cafile)
            sock = ctx.wrap_socket(sock, server_hostname=hote)
        sock.settimeout(timeout)
        self.sock = sock
        self.lecteur = LecteurLignes()
        self._file = []

    def envoyer(self, obj):
        self.sock.sendall(encoder(obj))

    def envoyer_brut(self, donnees):
        self.sock.sendall(donnees)

    def recevoir(self):
        while not self._file:
            try:
                data = self.sock.recv(4096)
            except (TimeoutError, ConnectionResetError, OSError):
                return None
            if not data:
                return None
            for ligne in self.lecteur.ajouter(data):
                self._file.append(decoder(ligne))
        return self._file.pop(0)

    def recevoir_type(self, type_attendu, max_messages=60):
        for _ in range(max_messages):
            msg = self.recevoir()
            if msg is None:
                raise AssertionError(f"Connexion fermée avant message '{type_attendu}'")
            if msg.get("type") == type_attendu:
                return msg
        raise AssertionError(f"Message '{type_attendu}' non reçu")

    def se_connecter(self, pseudo, jeton=None):
        msg = {"type": "login", "pseudo": pseudo}
        if jeton is not None:
            msg["jeton"] = jeton
        self.envoyer(msg)
        return self.recevoir()

    def fermer(self):
        try:
            self.sock.close()
        except OSError:
            pass


def attendre(predicat, delai=3.0, intervalle=0.05):
    limite = time.monotonic() + delai
    while time.monotonic() < limite:
        if predicat():
            return True
        time.sleep(intervalle)
    return predicat()
