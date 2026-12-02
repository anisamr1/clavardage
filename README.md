# Système de clavardage CLAVARDAGE/1

Application client-serveur en ligne de commande (CLI) développée en Python (bibliothèque standard + `pytest`) avec chiffrement TLS, authentification par jeton d'environnement, concurrence multi-fils et journalisation sécurisée.

## Installation et préparation

1. Cloner le dépôt et se placer à la racine :
   ```bash
   git clone <URL_DU_DEPOT>
   cd clavardage

python -m pip install pytest

export CLAVARDAGE_JETON="$(python -c 'import secrets; print(secrets.token_urlsafe(16))')"
openssl req -x509 -newkey rsa:2048 -nodes -keyout cle.pem -out cert.pem -days 30 \
  -subj "/CN=localhost" -addext "subjectAltName=DNS:localhost,IP:127.0.0.1"

python serveur.py --hote localhost --port 5000 --cert cert.pem --cle cle.pem

python client.py --hote localhost --port 5000 --pseudo Anis --tls --cafile cert.pem

python -m pytest -v

