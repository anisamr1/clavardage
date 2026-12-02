# Scénario de démonstration

1. Présentation de l'architecture TCP/TLS + JSON par ligne (`CLAVARDAGE/1`).
2. Démarrage du serveur avec `CLAVARDAGE_JETON` et certificats TLS (`cert.pem`, `cle.pem`).
3. Connexions clients et vérification des refus (`422`, `409`, `403`).
4. Échange de messages publics, messages privés (`/msg`), `/liste` et `/quitter`.
5. Test des entrées invalides ou hors limites (`400`, `413`).
6. Simulation d'une coupure et reconnexion au serveur.
7. Exécution de `python -m pytest -v` et rappel des limites connues.
