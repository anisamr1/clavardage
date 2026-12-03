# Système de clavardage `CLAVARDAGE/1`

Application client-serveur en ligne de commande (CLI) développée en Python (bibliothèque standard uniquement, avec `pytest` pour les tests), prenant en charge la concurrence multi-fils, la validation stricte des entrées, l'authentification par jeton (`CLAVARDAGE_JETON`), le chiffrement TLS et la journalisation sécurisée (`serveur.log`).

## Installation et préparation

1. Cloner le dépôt et se placer à la racine :
   ```bash
   git clone https://github.com/anisamr1/clavardage.git
   cd clavardage

python -m pip install pytest

openssl req -x509 -newkey rsa:2048 -nodes -keyout cle.pem -out cert.pem -days 30 \
  -subj "/CN=localhost" -addext "subjectAltName=DNS:localhost,IP:127.0.0.1"

export CLAVARDAGE_JETON="$(python -c 'import secrets; print(secrets.token_urlsafe(16))')"

python serveur.py --hote localhost --port 5000 --cert cert.pem --cle cle.pem

python client.py --hote localhost --port 5000 --pseudo Anis --tls --cafile cert.pem

python -m pytest -v

## Commandes disponibles dans le client

* **Texte simple :** envoie un message public à tous les utilisateurs connectés.
* **`/msg PSEUDO texte`** : envoie un message privé à `PSEUDO`.
* **`/liste`** : affiche la liste triée des pseudos connectés.
* **`/quitter`** : quitte proprement le salon.
* **`/aide`** : affiche l'aide des commandes.

## Limites connues

* Longueur maximale d'une ligne réseau fixée à `4096` octets (`\n` exclu) et d'un texte de message à `500` caractères.
* Pseudos limités à `3` à `20` caractères (`^[A-Za-z0-9-]{3,20}$`), unicité insensible à la casse.
* Certificat de développement auto-signé valable `30` jours ; pas d'interface graphique, pas de base de données ni d'historique conservé après arrêt du serveur.

