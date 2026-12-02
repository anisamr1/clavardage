import shutil
import socket
import subprocess

import pytest

import serveur as module_serveur
from client import ClientClavardage
from protocole import TAILLE_MAX_LIGNE
from serveur import Serveur, construire_contexte_tls
from tests.utilitaires import ClientBrut, attendre


@pytest.fixture
def serveur():
    s = Serveur(port=0)
    s.demarrer()
    yield s
    s.arreter()


def test_login_reussi(serveur):
    a = ClientBrut(serveur.port)
    assert a.se_connecter("Anis") == {"type": "bienvenue", "pseudo": "Anis"}
    a.fermer()


def test_pseudo_deja_utilise_meme_casse_differente(serveur):
    a = ClientBrut(serveur.port)
    b = ClientBrut(serveur.port)
    assert a.se_connecter("Anis")["type"] == "bienvenue"
    rep = b.se_connecter("Anis")
    assert rep["type"] == "erreur" and rep["code"] == 409
    a.fermer()
    b.fermer()


def test_message_avant_login_refuse(serveur):
    a = ClientBrut(serveur.port)
    a.envoyer({"type": "message", "texte": "salut"})
    rep = a.recevoir()
    assert rep["type"] == "erreur" and rep["code"] == 401
    a.fermer()


def test_message_public_recu_par_tous(serveur):
    a = ClientBrut(serveur.port)
    b = ClientBrut(serveur.port)
    a.se_connecter("Anis")
    b.se_connecter("ayoub")
    _ = a.recevoir_type("info")
    _ = b.recevoir_type("info")

    a.envoyer({"type": "message", "texte": "Bonjour tout le monde"})
    for c in (a, b):
        recu = c.recevoir_type("message")
        assert recu["de"] == "Anis"
        assert recu["texte"] == "Bonjour tout le monde"
    a.fermer()
    b.fermer()


def test_message_prive_et_vers_soi_meme(serveur):
    a = ClientBrut(serveur.port)
    b = ClientBrut(serveur.port)
    a.se_connecter("Anis")
    b.se_connecter("ayoub")

    a.envoyer({"type": "prive", "a": "ayoub", "texte": "secret"})
    prive_b = b.recevoir_type("prive")
    prive_a = a.recevoir_type("prive")
    assert prive_b["texte"] == "secret"
    assert prive_a["texte"] == "secret"

    a.envoyer({"type": "prive", "a": "Anis", "texte": "note"})
    assert a.recevoir_type("prive")["texte"] == "note"
    a.fermer()
    b.fermer()


def test_prive_destinataire_absent_404(serveur):
    a = ClientBrut(serveur.port)
    a.se_connecter("Anis")
    a.envoyer({"type": "prive", "a": "Fantome", "texte": "allo"})
    rep = a.recevoir_type("erreur")
    assert rep["code"] == 404
    a.fermer()


def test_liste_et_quitter(serveur):
    a = ClientBrut(serveur.port)
    b = ClientBrut(serveur.port)
    a.se_connecter("ayoub")
    b.se_connecter("Anis")

    a.envoyer({"type": "liste"})
    rep_liste = a.recevoir_type("liste")
    assert rep_liste["pseudos"] == ["Anis", "ayoub"]

    b.envoyer({"type": "quitter"})
    assert b.recevoir_type("au_revoir")["type"] == "au_revoir"
    assert b.recevoir() is None
    a.fermer()
    b.fermer()


def test_beaucoup_de_clients_simultanes(serveur):
    clients = [ClientBrut(serveur.port) for _ in range(20)]
    for i, c in enumerate(clients):
        assert c.se_connecter(f"user{i:02d}")["type"] == "bienvenue"
    clients[0].envoyer({"type": "liste"})
    assert len(clients[0].recevoir_type("liste")["pseudos"]) == 20
    for c in clients:
        c.fermer()


def test_deconnexion_brutale_n_affecte_pas_les_autres(serveur):
    a = ClientBrut(serveur.port)
    b = ClientBrut(serveur.port)
    a.se_connecter("Anis")
    b.se_connecter("ayoub")
    a.sock.close()

    assert attendre(lambda: any(
        (m := b.recevoir_type("info")) and "quitté" in m.get("texte", "") and "Anis" in m.get("texte", "")
        for _ in range(10)
    ))
    b.envoyer({"type": "liste"})
    assert b.recevoir_type("liste")["pseudos"] == ["ayoub"]
    b.fermer()


def test_json_invalide_et_texte_trop_long(serveur):
    a = ClientBrut(serveur.port)
    a.se_connecter("Anis")
    a.envoyer_brut(b"{pas du json\n")
    assert a.recevoir_type("erreur")["code"] == 400

    a.envoyer({"type": "message", "texte": "x" * 501})
    assert a.recevoir_type("erreur")["code"] == 413
    a.fermer()


def test_ligne_surdimensionnee_coupe_connexion(serveur):
    a = ClientBrut(serveur.port)
    a.se_connecter("Anis")
    a.envoyer_brut(b"x" * (TAILLE_MAX_LIGNE + 904))
    assert a.recevoir_type("erreur")["code"] == 413
    assert a.recevoir() is None
    a.fermer()


def test_50_connexions_muettes_ne_bloquent_pas(serveur):
    muets = [socket.create_connection(("127.0.0.1", serveur.port), timeout=2.0) for _ in range(50)]
    a = ClientBrut(serveur.port)
    assert a.se_connecter("Anis")["type"] == "bienvenue"
    a.fermer()
    for m in muets:
        m.close()


def test_client_muet_deconnecte_apres_delai():
    ancien_delai = module_serveur.DELAI_INACTIVITE
    module_serveur.DELAI_INACTIVITE = 1
    s = Serveur(port=0)
    s.demarrer()
    try:
        a = ClientBrut(s.port, timeout=3.0)
        assert a.se_connecter("Anis")["type"] == "bienvenue"
        assert a.recevoir_type("erreur")["code"] == 408
        assert a.recevoir() is None
        a.fermer()
    finally:
        s.arreter()
        module_serveur.DELAI_INACTIVITE = ancien_delai


def test_jeton_requis_et_verifie():
    s = Serveur(port=0, jeton="secret-de-test")
    s.demarrer()
    try:
        a = ClientBrut(s.port)
        b = ClientBrut(s.port)
        assert a.se_connecter("Anis")["code"] == 403
        assert b.se_connecter("ayoub", jeton="secret-de-test")["type"] == "bienvenue"
        a.fermer()
        b.fermer()
    finally:
        s.arreter()


def test_tls_fonctionne_et_refuse_texte_clair(tmp_path):
    if shutil.which("openssl") is None:
        pytest.skip("openssl absent")
    cert = str(tmp_path / "cert.pem")
    cle = str(tmp_path / "cle.pem")
    subprocess.run(
        [
            "openssl",
            "req",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-keyout",
            cle,
            "-out",
            cert,
            "-days",
            "2",
            "-subj",
            "/CN=localhost",
            "-addext",
            "subjectAltName=DNS:localhost,IP:127.0.0.1",
        ],
        check=True,
        capture_output=True,
    )
    s = Serveur(hote="localhost", port=0, contexte_tls=construire_contexte_tls(cert, cle))
    s.demarrer()
    try:
        recus = []
        c = ClientClavardage("localhost", s.port, "Anis", cafile=cert, tls=True, sortie=recus.append)
        c.connecter()
        assert any("Connecté" in ligne for ligne in recus)
        c.fermer()

        clair = ClientBrut(s.port, hote="localhost", timeout=1.5)
        clair.envoyer({"type": "login", "pseudo": "Intrus"})
        assert clair.recevoir() is None
        clair.fermer()
    finally:
        s.arreter()
