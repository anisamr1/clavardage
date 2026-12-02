# Dossier de conception — CLAVARDAGE/1

## 1. Vue d'ensemble et choix du protocole
Le protocole `CLAVARDAGE/1` utilise TCP (port 5000 par défaut), des messages JSON compacts encodés en UTF-8 terminés par `\n`, une limite de 4 096 octets par ligne, 500 caractères par texte, et des pseudos de 3 à 20 caractères (`[A-Za-z0-9-]{3,20}`) uniques sans distinction de casse.

* **Serveur (`serveur.py`) :** un fil accepte les connexions et lance un fil par client (`_servir`), découpe le flux avec `LecteurLignes` et protège `Salon` ainsi que l'envoi de chaque `Client` par des verrous (`threading.Lock`).
* **Client (`client.py`) :** un fil de réception lit en continu via un générateur (`messages`), affiche les messages reçus et tente une reconnexion bornée en cas de coupure ; le fil principal gère la saisie utilisateur.

## 2. Sécurité et limites
* `LecteurLignes` contrôle la taille des lignes et du tampon avant `\n` afin d'éviter la saturation mémoire (`413`).
* Le jeton `CLAVARDAGE_JETON` est lu via `os.environ.get` et vérifié par `hmac.compare_digest` (`403` si invalide).
* TLS (`TLSv1.2` minimum côté serveur et vérification du certificat + `server_hostname` côté client) chiffre les échanges.
* `serveur.log` enregistre les événements sans stocker le contenu des messages ni les secrets.

## 3. Écarts finaux
* Exécution des tests automatisés via `python -m pytest -v` dans l'environnement local.
