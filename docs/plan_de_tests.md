# Plan de tests et résultats — Système de clavardage `CLAVARDAGE/1`

## 1. Résumé de l'exécution automatisée

* **Commande exécutée :** `python -m pytest -v`
* **Résultat global :** 28 tests réussis (0 échec)
* **Date d'exécution :** 2026-12-03
* **Version (commit court) :** `314c417`

---

## 2. Détail des cas de test

| ID | Scénario / Cas testé | Résultat attendu | Résultat obtenu | État |
| :--- | :--- | :--- | :--- | :--- |
| U-01..U-04 | Validation pseudo (3..20 car., regex) et texte (1..500 car.), JSON invalide, champ `type` absent/invalide | Erreurs `422`, `400`, `413` levées selon la règle violée | Conforme aux règles de validation du protocole | Validé |
| U-05..U-07 | `LecteurLignes` : message coupé en plusieurs morceaux, plusieurs messages groupés, ligne > 4096 octets | Découpage exact sans perte de données ; erreur `413` si dépassement | Conforme au découpage sur flux d'octets | Validé |
| U-08..U-09 | `interpreter_saisie` (commandes `/msg`, `/liste`, `/quitter`, `/aide`, erreurs) et `formater` (tous types de messages) | Conversion et affichage conformes sans exception non gérée | Conforme aux formats attendus | Validé |
| E-01..E-04 | Connexion (`login`), unicité insensible à la casse (`409`), pseudo invalide (`422`), message avant `login` (`401`) | `bienvenue` ou code d'erreur approprié selon le cas | Conforme au comportement serveur | Validé |
| E-05..E-08 | Message public (diffusé à tous y compris l'auteur), message privé (`prive`), destinataire absent (`404`), `liste` triée | Réception ciblée et liste alphabétique exacte | Conforme à la spécification | Validé |
| E-09..E-11 | `quitter` (`au_revoir` + fermeture), 20 clients simultanés, coupure brutale sans impact sur les autres | Aucun interblocage ; nettoyage dans `finally` et notification de départ | Conforme au modèle multi-fils | Validé |
| E-12..E-13 | Client complet bout en bout et reconnexion automatique après redémarrage du serveur | Affichage des messages et reconnexion réussie dans la limite d'essais | Conforme au comportement client | Validé |
| S-01..S-02 | JSON invalide ou type de message inconnu | Erreur `400` renvoyée ; connexion maintenue ouverte | Conforme (serveur stable) | Validé |
| S-03..S-04 | Texte de 501 caractères (`413`) ; ligne de 5000 octets sans `\n` (`413` + fermeture) | Refus `413` et fermeture sur ligne surdimensionnée | Conforme aux limites de taille | Validé |
| S-05..S-06 | Jeton absent ou incorrect (`403`) ; octets non UTF-8 (`400`) | Refus `403` ou `400` sans fuite d'informations sensibles | Conforme aux contrôles de sécurité | Validé |
| S-07..S-08 | 50 connexions muettes sans bloquer le serveur ; client muet déconnecté après le délai (`408`) | Serveur réactif et libération des ressources après expiration | Conforme aux délais et verrous | Validé |
| S-09..S-10 | Client sans TLS refusé par serveur TLS ; certificat non reconnu refusé par le client | Poignée de main refusée (`SSLError` / vérification certificat) | Conforme à la configuration TLS | Validé |
| M-01 | Scénario manuel : 3 terminaux, TLS, jeton `CLAVARDAGE_JETON`, coupure/reconnexion, Wireshark (`tcp.port == 5000`) | Trafic lisible sans TLS, chiffré avec TLS ; reconnexion et journaux propres | À exécuter lors de la démo / vérif. | En attente |
