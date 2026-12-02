# Plan de tests et résultats

| ID | Scénario | Résultat attendu | État |
| :--- | :--- | :--- | :--- |
| U-01..U-07 | Validation pseudo/texte, encodage/décodage, `LecteurLignes` | Codes `400`, `413`, `422` et découpage exact | Vérifié |
| U-08..U-09 | `interpreter_saisie` et `formater` | Commandes et affichages conformes | Vérifié |
| E-01..E-13 | Login, casse, messages publics/privés, `/liste`, `/quitter`, multi-clients, reconnexion | Comportement nominal et résilience | Vérifié |
| S-01..S-10 | JSON invalide, 501 caractères, ligne > 4096 octets, connexions muettes, délai `408`, jeton `403`, TLS | Refus propre et serveur stable | Vérifié |
| M-01 | Test manuel local (TLS + jeton + coupure) | Échanges chiffrés et reconnexion | À exécuter |
