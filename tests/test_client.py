import pytest

import client as module_client
from client import ClientClavardage, formater, interpreter_saisie
from serveur import Serveur
from tests.utilitaires import attendre


def test_interpreter_saisie_commandes():
    assert interpreter_saisie("") is None
    assert interpreter_saisie("   ") is None
    assert interpreter_saisie("Bonjour") == {"type": "message", "texte": "Bonjour"}
    assert interpreter_saisie("/liste") == {"type": "liste"}
    assert interpreter_saisie("/quitter") == {"type": "quitter"}
    assert interpreter_saisie("/aide") == {"type": "aide"}
    assert interpreter_saisie("/msg ayoub salut") == {
        "type": "prive",
        "a": "ayoub",
        "texte": "salut",
    }

    with pytest.raises(ValueError):
        interpreter_saisie("/msg")
    with pytest.raises(ValueError):
        interpreter_saisie("/inconnu")


def test_formater_types_messages():
    assert formater({"type": "message", "de": "Anis", "texte": "Salut", "heure": "10:05"}, "ayoub") == "[10:05] Anis : Salut"
    assert formater({"type": "prive", "de": "Anis", "a": "ayoub", "texte": "Chut", "heure": "10:06"}, "ayoub") == "[10:06] (privé de Anis) Chut"
    assert formater({"type": "prive", "de": "ayoub", "a": "Anis", "texte": "Ok", "heure": "10:07"}, "ayoub") == "[10:07] (privé à Anis) Ok"
    assert formater({"type": "info", "texte": "ayoub a rejoint le salon"}, "Anis") == "* ayoub a rejoint le salon"
    assert formater({"type": "liste", "pseudos": ["Anis", "ayoub"]}, "Anis") == "Connectés : Anis, ayoub"
    assert formater({"type": "erreur", "code": 409, "message": "pseudo déjà utilisé"}, "Anis") == "! Erreur 409 : pseudo déjà utilisé"


def test_client_de_bout_en_bout():
    serveur = Serveur(port=0)
    serveur.demarrer()
    try:
        sortie_a, sortie_b = [], []
        a = ClientClavardage("127.0.0.1", serveur.port, "Anis", sortie=sortie_a.append)
        b = ClientClavardage("127.0.0.1", serveur.port, "ayoub", sortie=sortie_b.append)
        a.connecter()
        a.demarrer_reception()
        b.connecter()
        b.demarrer_reception()

        a.envoyer({"type": "message", "texte": "Bonjour ayoub"})
        assert attendre(lambda: any("Anis : Bonjour ayoub" in ligne for ligne in sortie_b))

        b.envoyer({"type": "prive", "a": "Anis", "texte": "chut"})
        assert attendre(lambda: any("(privé de ayoub) chut" in ligne for ligne in sortie_a))

        a.fermer()
        b.fermer()
    finally:
        serveur.arreter()


def test_client_se_reconnecte_apres_redemarrage_serveur():
    ancienne_pause = module_client.PAUSE_RECONNEXION
    module_client.PAUSE_RECONNEXION = 0.2
    serveur = Serveur(port=0)
    serveur.demarrer()
    port = serveur.port
    sortie = []
    a = ClientClavardage("127.0.0.1", port, "Anis", sortie=sortie.append)
    a.connecter()
    a.demarrer_reception()
    serveur.arreter()

    assert attendre(lambda: any("Connexion perdue" in ligne for ligne in sortie), delai=4.0)
    nouveau = Serveur(port=port)
    nouveau.demarrer()
    try:
        assert attendre(
            lambda: sum("Connecté en tant que" in ligne for ligne in sortie) >= 2,
            delai=8.0,
        )
    finally:
        a.fermer()
        nouveau.arreter()
        module_client.PAUSE_RECONNEXION = ancienne_pause
