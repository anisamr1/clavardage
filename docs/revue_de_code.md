# Revue de code croisée — Système de clavardage `CLAVARDAGE/1`

## 1. Organisation de la revue

La revue de code a été réalisée de manière croisée entre **Anis** et **Ayoub** sur la branche `main` avant la préparation de la remise `v1.0-remise` :

* **Revue des modules cœur (`protocole.py` et `serveur.py`) :** relue conjointement afin de vérifier la conformité au protocole `CLAVARDAGE/1`, la gestion des verrous (`threading.Lock`), la validation des entrées et la sécurité (`CLAVARDAGE_JETON`, TLS, `serveur.log`).
* **Revue du client CLI (`client.py`) et des tests (`tests/`) :** relue afin de vérifier la synchronisation entre les fils de saisie et de réception, la reconnexion automatique, le formatage des messages et la couverture des 28 tests automatisés (`pytest`).

---

## 2. Points clés vérifiés et observations

| Fichier / Composant | Élément vérifié | Constat et décision |
| :--- | :--- | :--- |
| `protocole.py` (`LecteurLignes`) | Découpage du flux TCP en lignes et contrôle de `4096` octets | Contrôle de la taille du tampon avant même la détection de `\n` afin d'éviter la saturation mémoire sur une ligne interminable. |
| `protocole.py` (`valider_pseudo`, `valider_texte`, `decoder`) | Validation stricte des types, longueurs (`3..20` et `1..500`) et encodage UTF-8 / JSON | Retour des codes d'erreur attendus (`400`, `413`, `422`) sans lever d'exception non interceptée. |
| `serveur.py` (`Salon`, `_servir`, `_boucle_client`) | Concurrence multi-fils, unicité insensible à la casse, délais (`10s` / `300s`) et arrêt propre | Verrous maintenus sur des sections critiques courtes ; diffusion hors verrou et nettoyage systématique dans `finally`. |
| `serveur.py` & `client.py` | Authentification (`CLAVARDAGE_JETON`) et chiffrement (`TLSv1.2+`) | Comparaison sécurisée via `hmac.compare_digest` ; jeton et messages sensibles exclus de `serveur.log`. |
| `tests/test_protocole.py` | Cohérence du test `test_pseudo_invalide_court_ou_accent` avec la limite de `20` caractères | Ajustement du test pour vérifier explicitement le rejet d'un pseudo de `21` caractères (`"A" * 21`), validant les 28 tests `pytest`. |

---

## 3. Conclusion de la revue

* Aucun défaut bloquant ou vulnérabilité critique n'a été relevé lors de la revue finale.
* La suite complète des tests (`python -m pytest -v`) passe avec **28 tests réussis sur 28**.
* Le code et la documentation sont prêts pour la démonstration et la remise finale.
