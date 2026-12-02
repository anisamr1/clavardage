import pytest

from protocole import (
    ErreurProtocole,
    LecteurLignes,
    decoder,
    encoder,
    valider_pseudo,
    valider_texte,
)


def test_encoder_et_decoder_aller_retour():
    paquet = encoder({"type": "login", "pseudo": "Anis"})
    assert paquet.endswith(b"\n")
    assert decoder(paquet[:-1]) == {"type": "login", "pseudo": "Anis"}


def test_message_avec_emoji():
    paquet = encoder({"type": "message", "texte": "Salut 👋🚀"})
    assert decoder(paquet[:-1])["texte"] == "Salut 👋🚀"


def test_texte_exactement_500_caracteres():
    texte = "a" * 500
    assert len(valider_texte(texte)) == 500


def test_pseudo_3_caracteres_valide():
    assert valider_pseudo("Yac") == "Yac"


def test_pseudo_invalide_court_ou_accent():
    with pytest.raises(ErreurProtocole) as exc1:
        valider_pseudo("ab")
    assert exc1.value.code == 422

    with pytest.raises(ErreurProtocole) as exc2:
        valider_pseudo("A" * 21)
    assert exc2.value.code == 422


def test_octet_de_controle_invalide_dans_json():
    with pytest.raises(ErreurProtocole) as exc:
        decoder(b'{"type":"message","texte":"ligne1\nligne2"}')
    assert exc.value.code == 400


def test_deux_messages_dans_meme_lecture():
    lecteur = LecteurLignes()
    lignes = lecteur.ajouter(b'{"type":"liste"}\n{"type":"quitter"}\n')
    assert lignes == [b'{"type":"liste"}', b'{"type":"quitter"}']


def test_message_coupe_en_trois_morceaux():
    lecteur = LecteurLignes()
    assert lecteur.ajouter(b'{"type":') == []
    assert lecteur.ajouter(b'"message","texte":') == []
    assert lecteur.ajouter(b'"ok"}\n') == [b'{"type":"message","texte":"ok"}']


def test_tampon_depasse_limite_avant_saut_de_ligne():
    lecteur = LecteurLignes(taille_max=20)
    with pytest.raises(ErreurProtocole) as exc:
        lecteur.ajouter(b"x" * 25)
    assert exc.value.code == 413
