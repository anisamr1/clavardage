# Revue de code et de sécurité

## Points vérifiés
* **Validation et limites :** lecture sécurisée des champs via `.get()`, validation des types/pseudos/textes et contrôle de taille dans `LecteurLignes`.
* **Secrets et TLS :** jeton via variable d'environnement et `hmac.compare_digest`, `.gitignore` ignore `*.pem`, `*.log`, `venv/`, `.env`, et TLS vérifié côté client.
* **Concurrence et nettoyage :** verrous sur `Salon` et sur l'envoi de chaque `Client`, diffusion hors verrou du salon, et fermeture propre dans `finally`.
