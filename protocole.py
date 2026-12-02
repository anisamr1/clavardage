"""Protocole CLAVARDAGE/1 : un objet JSON par ligne, en UTF-8, terminé par \\n."""

import json
import re

TAILLE_MAX_LIGNE = 4096
TAILLE_MAX_TEXTE = 500
MOTIF_PSEUDO = re.compile(r"^[A-Za-z0-9-]{3,20}$")

MAL_FORME = 400
NON_CONNECTE = 401
JETON_INVALIDE = 403
INTROUVABLE = 404
DELAI_DEPASSE = 408
PSEUDO_PRIS = 409
TROP_LONG = 413
PSEUDO_INVALIDE = 422
ERREUR_INTERNE = 500


class ErreurProtocole(Exception):
    """Erreur de protocole portant un code et un message à renvoyer au client."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def encoder(message):
    """dict -> octets : JSON compact + saut de ligne."""
    if not isinstance(message, dict):
        raise ErreurProtocole(MAL_FORME, "le message doit être un objet JSON")
    texte = json.dumps(message, ensure_ascii=False, separators=(",", ":"))
    return (texte + "\n").encode("utf-8")


def decoder(ligne):
    """octets (sans \\n) -> dict. Lève ErreurProtocole si la ligne est invalide."""
    if isinstance(ligne, (bytes, bytearray)) and len(ligne) > TAILLE_MAX_LIGNE:
        raise ErreurProtocole(TROP_LONG, "ligne trop longue")
    try:
        texte = ligne.decode("utf-8")
        message = json.loads(texte)
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ErreurProtocole(MAL_FORME, "JSON invalide") from None

    if not isinstance(message, dict) or not isinstance(message.get("type"), str):
        raise ErreurProtocole(MAL_FORME, "champ 'type' manquant ou invalide")
    return message


def valider_pseudo(pseudo):
    """Valide un pseudo selon CLAVARDAGE/1."""
    if not isinstance(pseudo, str) or not re.fullmatch(r"[A-Za-z0-9-]{3,20}", pseudo):
        raise ErreurProtocole(
            PSEUDO_INVALIDE,
            "pseudo invalide (3 à 20 caractères : lettres, chiffres ou '-')",
        )
    return pseudo

def valider_texte(texte):
    """Valide le texte d'un message (non vide, max 500 caractères)."""
    if not isinstance(texte, str) or not texte.strip():
        raise ErreurProtocole(MAL_FORME, "texte manquant ou vide")
    if len(texte) > TAILLE_MAX_TEXTE:
        raise ErreurProtocole(
            TROP_LONG, f"texte trop long (maximum {TAILLE_MAX_TEXTE} caractères)"
        )
    return texte.strip()


class LecteurLignes:
    """Découpe un flux d'octets en lignes complètes (gère messages coupés ou groupés)."""

    def __init__(self, taille_max=TAILLE_MAX_LIGNE):
        self.tampon = b""
        self.taille_max = taille_max

    def ajouter(self, donnees):
        """Ajoute des octets reçus ; retourne la liste des lignes complètes (sans \\n)."""
        if not isinstance(donnees, (bytes, bytearray)):
            raise ErreurProtocole(MAL_FORME, "données réseau invalides")

        self.tampon += bytes(donnees)
        lignes = []

        while b"\n" in self.tampon:
            ligne, self.tampon = self.tampon.split(b"\n", 1)
            if len(ligne) > self.taille_max:
                raise ErreurProtocole(TROP_LONG, "ligne trop longue")
            lignes.append(ligne)

        if len(self.tampon) > self.taille_max:
            raise ErreurProtocole(TROP_LONG, "ligne trop longue")

        return lignes
