# Dossier de conception — Système de clavardage `CLAVARDAGE/1`

## 1. Vue d'ensemble et choix du protocole

Le projet adopte la spécification **`CLAVARDAGE/1`** telle que définie dans le cahier des charges, sans ajout de commandes serveur supplémentaires afin de garantir une compatibilité totale avec les tests et le client CLI.

* **Transport et format :** TCP (port `5000` par défaut, chiffrable par TLS 1.2+), échanges constitués d'un objet JSON compact par ligne encodé en UTF-8 et terminé par `\n`.
* **Serveur (`serveur.py`) :** Un fil principal (`_boucle_accept`) accepte les connexions entrantes et crée un fil dédié (`threading.Thread`, `daemon=True`) par client (`_servir`). Chaque client dispose d'un `LecteurLignes` pour découper le flux d'octets et d'un verrou d'envoi (`_verrou_envoi`). L'état partagé des pseudos connectés est géré dans `Salon`, protégé par un verrou (`_verrou`) avec sections critiques courtes.
* **Client (`client.py`) :** Deux fils d'exécution fonctionnent en parallèle : le fil principal (`boucle_saisie`) lit l'entrée clavier et envoie les requêtes, tandis qu'un fil de réception (`_reception`) lit en continu le flux du serveur via le générateur `messages()`, affiche les messages formatés et gère la reconnexion automatique bornée.
* **Journalisation et secrets :** Les événements et erreurs techniques sont consignés dans `serveur.log` via `logging` sans jamais enregistrer le contenu des messages ni les secrets. Le jeton d'accès (`CLAVARDAGE_JETON`) est lu uniquement via `os.environ.get()`.

---

## 2. Spécification du protocole `CLAVARDAGE/1`

### 2.1 Limites et règles de validation

| Paramètre | Règle / Limite | Code d'erreur en cas de violation |
| :--- | :--- | :--- |
| Taille maximale d'une ligne | `4096` octets (`\n` exclu) | `413` + fermeture immédiate de la connexion |
| Taille maximale d'un texte | `500` caractères (non vide après `.strip()`) | `400` (vide) ou `413` (`> 500` caractères) |
| Format du pseudo | `3` à `20` caractères : `^[A-Za-z0-9-]{3,20}$` | `422` (`PSEUDO_INVALIDE`) |
| Unicité du pseudo | Insensible à la casse (`pseudo.lower()`) | `409` (`PSEUDO_PRIS`) |
| Encodage et structure | JSON valide en UTF-8, objet `dict` avec clé `"type"` (`str`) | `400` (`MAL_FORME`) |

### 2.2 Messages du client vers le serveur

| Type | Champs obligatoires / optionnels | Exemple JSON valide | Réponses possibles |
| :--- | :--- | :--- | :--- |
| `login` | `pseudo` (`str`), `jeton` (`str`, si exigé) | `{"type":"login","pseudo":"Anis"}` | `bienvenue` (+ `info` diffusé), ou erreur `400`, `403`, `409`, `422` |
| `message` | `texte` (`str`, 1..500 car.) | `{"type":"message","texte":"Bonjour"}` | `message` diffusé à tous, ou erreur `400`, `401`, `413` |
| `prive` | `a` (`str`), `texte` (`str`, 1..500 car.) | `{"type":"prive","a":"Ayoub","texte":"Salut"}` | `prive` envoyé à `a` et à l'expéditeur, ou erreur `400`, `401`, `404`, `413` |
| `liste` | *(aucun)* | `{"type":"liste"}` | `liste`, ou erreur `401` |
| `quitter` | *(aucun)* | `{"type":"quitter"}` | `au_revoir` puis fermeture du socket |

### 2.3 Messages du serveur vers le client

| Type | Champs | Exemple JSON valide | Déclencheur |
| :--- | :--- | :--- | :--- |
| `bienvenue` | `pseudo` | `{"type":"bienvenue","pseudo":"Anis"}` | `login` accepté |
| `message` | `de`, `texte`, `heure` (`HH:MM`) | `{"type":"message","de":"Anis","texte":"Bonjour","heure":"10:05"}` | Diffusion d'un message public (auteur inclus) |
| `prive` | `de`, `a`, `texte`, `heure` | `{"type":"prive","de":"Anis","a":"Ayoub","texte":"Salut","heure":"10:06"}` | Envoi d'un message privé |
| `liste` | `pseudos` (liste triée) | `{"type":"liste","pseudos":["Anis","Ayoub"]}` | Réponse à `liste` |
| `info` | `texte` | `{"type":"info","texte":"Anis a rejoint le salon"}` | Arrivée ou départ d'un membre du salon |
| `erreur` | `code` (`int`), `message` (`str`) | `{"type":"erreur","code":404,"message":"destinataire introuvable"}` | Requête refusée |
| `au_revoir` | *(aucun)* | `{"type":"au_revoir"}` | Réponse à `quitter` |

### 2.4 Codes d'erreur

| Code | Constante | Signification | Cause typique |
| :--- | :--- | :--- | :--- |
| `400` | `MAL_FORME` | Message mal formé | JSON invalide, UTF-8 invalide, champ `type` absent/inconnu, texte vide, déjà connecté |
| `401` | `NON_CONNECTE` | Connexion requise | Commande envoyée avant `login` |
| `403` | `JETON_INVALIDE` | Jeton d'accès invalide | Jeton absent ou différent de `CLAVARDAGE_JETON` |
| `404` | `INTROUVABLE` | Destinataire introuvable | Message privé vers un pseudo absent du salon |
| `408` | `DELAI_DEPASSE` | Délai d'inactivité dépassé | Silence supérieur à `300` secondes |
| `409` | `PSEUDO_PRIS` | Pseudo déjà utilisé | Pseudo identique déjà actif (casse ignorée) |
| `413` | `TROP_LONG` | Contenu trop long | Texte `> 500` caractères, ou ligne `> 4096` octets (fermeture) |
| `422` | `PSEUDO_INVALIDE` | Pseudo invalide | Hors motif `^[A-Za-z0-9-]{3,20}$` |
| `500` | `ERREUR_INTERNE` | Erreur interne | Exception inattendue côté serveur (trace dans `serveur.log` uniquement) |

---

## 3. Diagrammes de séquence

### 3.1 Scénario 1 : Connexion réussie

```mermaid
sequenceDiagram
    participant A as Client Anis
    participant S as Serveur
    participant B as Client Ayoub
    A->>S: {"type":"login","pseudo":"Anis"}
    S-->>A: {"type":"bienvenue","pseudo":"Anis"}
    S-->>A: {"type":"info","texte":"Anis a rejoint le salon"}
    S-->>B: {"type":"info","texte":"Anis a rejoint le salon"}

sequenceDiagram
    participant C as Client Intrusion
    participant S as Serveur
    Note over S: "Anis" est déjà enregistré sous la clé "anis"
    C->>S: {"type":"login","pseudo":"ANIS"}
    S-->>C: {"type":"erreur","code":409,"message":"pseudo déjà utilisé"}

sequenceDiagram
    participant A as Client Anis
    participant S as Serveur
    participant B as Client Ayoub
    A->>S: {"type":"message","texte":"Bonjour tout le monde"}
    S-->>A: {"type":"message","de":"Anis","texte":"Bonjour tout le monde","heure":"10:05"}
    S-->>B: {"type":"message","de":"Anis","texte":"Bonjour tout le monde","heure":"10:05"}

sequenceDiagram
    participant A as Client Anis
    participant S as Serveur
    participant B as Client Ayoub
    A->>S: {"type":"prive","a":"Ayoub","texte":"Tu viens ?"}
    alt Ayoub est connecté
        S-->>B: {"type":"prive","de":"Anis","a":"Ayoub","texte":"Tu viens ?","heure":"10:06"}
        S-->>A: {"type":"prive","de":"Anis","a":"Ayoub","texte":"Tu viens ?","heure":"10:06"}
    else Ayoub est absent
        S-->>A: {"type":"erreur","code":404,"message":"destinataire introuvable"}
    end

sequenceDiagram
    participant A as Client Anis
    participant S as Serveur
    participant B as Client Ayoub
    A-xS: Fermeture brutale du socket (EOF / ConnectionResetError)
    Note over S: finally -> salon.retirer(Anis) + close()
    S-->>B: {"type":"info","texte":"Anis a quitté le salon"}

PROCÉDURE boucle_accept():
    TANT QUE arrêt NON demandé:
        sock, adresse <- ecoute.accept()
        DÉMARRER fil daemon servir(sock, adresse)

PROCÉDURE servir(sock, adresse):
    client <- Client(sock, adresse)
    ESSAYER:
        sock.settimeout(DELAI_HANDSHAKE)
        SI contexte_tls EST actif:
            sock <- contexte_tls.wrap_socket(sock, server_side=True)
            client.sock <- sock
        sock.settimeout(DELAI_INACTIVITE)
        boucle_client(client)
    ATTRAPER ssl.SSLError:
        journaliser WARNING "TLS refusé"
    ATTRAPER (ConnectionError, TimeoutError, OSError):
        journaliser INFO "Connexion interrompue"
    ATTRAPER Exception:
        journaliser EXCEPTION "Erreur interne"
        envoyer erreur 500 générique au client
    FINALEMENT:
        SI salon.retirer(client) EST VRAI:
            diffuser {"type": "info", "texte": "<pseudo> a quitté le salon"}
        fermer client.sock proprement

PROCÉDURE boucle_client(client):
    lecteur <- LecteurLignes()
    TANT QUE VRAI:
        octets <- client.sock.recv(4096)
        SI TimeoutError: envoyer erreur 408; RETOURNER
        SI octets EST VIDE: RETOURNER
        lignes <- lecteur.ajouter(octets)  # lève 413 si > 4096 octets
        POUR CHAQUE ligne DANS lignes:
            msg <- decoder(ligne)
            continuer <- traiter(client, msg)
            SI NON continuer: RETOURNER

PROCÉDURE boucle_saisie():
    afficher aide
    TANT QUE ferme N'EST PAS activé:
        ligne <- input()
        msg <- interpreter_saisie(ligne)
        SI msg == {"type": "aide"}: afficher aide; CONTINUER
        envoyer(msg)
        SI msg["type"] == "quitter": attendre brièvement ferme; SORTIR
    fermer()

PROCÉDURE reception():
    TANT QUE ferme N'EST PAS activé:
        POUR CHAQUE msg DANS flux_messages:
            SI msg["type"] == "au_revoir": activer ferme; RETOURNER
            afficher formater(msg, moi)
        # Flux terminé ou erreur réseau
        SI ferme EST activé: RETOURNER
        afficher "Connexion perdue"
        SI NON reconnecter(): activer ferme; RETOURNER

## 5. Sécurité et analyse des menaces

| # | Menace | Mesure de protection mise en place | Localisation dans le code |
| :--- | :--- | :--- | :--- |
| M1 | Saturation mémoire par ligne infinie sans `\n` | Limite stricte de `4096` octets sur `self.tampon` et chaque ligne, erreur `413` et fermeture immédiate | `protocole.py` (`LecteurLignes.ajouter`), `serveur.py` (`_boucle_client`) |
| M2 | Usurpation d'identité par variation de casse (`Anis` / `anis`) | Normalisation des clés en minuscules (`pseudo.lower()`) dans un bloc protégé par `threading.Lock` | `serveur.py` (`Salon.ajouter`) |
| M3 | Écoute passive du trafic réseau (sniffing) | Chiffrement TLS (`TLSv1.2` minimum), vérification du certificat et du `server_hostname` côté client | `serveur.py` (`construire_contexte_tls`), `client.py` (`connecter`) |
| M4 | Accès non autorisé / attaque temporelle sur le jeton | Jeton lu depuis `CLAVARDAGE_JETON` (`os.environ`) et comparé via `hmac.compare_digest` | `serveur.py` (`_login`, `main`) |
| M5 | Injection de JSON malformé, octets non-UTF-8 ou champs manquants | Décodage protégé (`UnicodeDecodeError`, `JSONDecodeError`), validation de types et accès via `msg.get()` | `protocole.py` (`decoder`, `valider_pseudo`, `valider_texte`) |
| M6 | Déni de service par clients muets ou lents | Un fil par client, `DELAI_HANDSHAKE = 10s`, `DELAI_INACTIVITE = 300s` (erreur `408`), diffusion hors verrou du salon | `serveur.py` (`_servir`, `Salon.diffuser`) |
| M7 | Fuite de secrets ou de messages privés dans les journaux ou Git | Exclusion des messages et secrets dans `logging`, règles `.gitignore` pour `*.pem`, `*.log`, `venv/`, `.env` | `serveur.py` (`_login`, `_servir`), `.gitignore` |

## 6. Découpage en tâches

| N° | Tâche | Responsable | Dépendances | Estimation | Jalon |
| :--- | :--- | :--- | :--- | :--- | :--- |
| T01 | Initialisation du dépôt Git, `.gitignore` et structure du projet | Anis | — | 1 h | S10 |
| T02 | Rédaction du dossier de conception, diagrammes et analyse des menaces | Anis & Ayoub | T01 | 4 h | S11 |
| T03 | Compréhension de `protocole.py` et ajout des tests unitaires de délimitation/validation | Anis | T01 | 3 h | S11 |
| T04 | Implémentation du serveur séquentiel (`Client`, `Salon`, `_boucle_client`, `_login`) | Anis | T03 | 4 h | S11 |
| T05 | Passage au serveur multi-clients (`threading.Thread` par client et verrous `Lock`) | Anis | T04 | 3 h | S11 |
| T06 | Implémentation des commandes serveur (`message`, `prive`, `liste`, `quitter`) | Ayoub | T05 | 4 h | S12 |
| T07 | Gestion de la robustesse, délais d'attente (`408`), arrêt propre (`shutdown`) et `serveur.log` | Anis | T06 | 3 h | S12 |
| T08 | Sécurisation : jeton d'accès (`hmac.compare_digest`) et support TLS (`ssl`) | Ayoub | T07 | 4 h | S12 |
| T09 | Implémentation du client CLI (fils saisie/réception, formatage, reconnexion auto) | Ayoub | T03, T08 | 5 h | S13 |
| T10 | Exécution des tests `pytest`, revue de code croisée et préparation de la démo | Anis & Ayoub | T09 | 4 h | S14 |

---

## 7. Organisation Git

* **Branches :** `main` contient les versions stables et validées ; les développements sont réalisés sur des branches dédiées (`feature/...`) puis fusionnés vers `main`.
* **Convention de commits :** Messages concis au présent avec préfixe explicite (`feat:`, `fix:`, `test:`, `docs:`).
* **Remise :** Étiquette annotée `v1.0-remise` posée sur le commit final de `main`.

---

## 8. Écarts finaux avec la conception initiale

* Aucun écart fonctionnel par rapport au protocole `CLAVARDAGE/1` : l'ensemble des types de messages, codes d'erreur (`400` à `500`), limites (`4096` octets, `500` caractères, pseudo `3..20`) et mécanismes de sécurité (TLS et `CLAVARDAGE_JETON`) sont conformes à la spécification.
* Lors de la phase de vérification finale, un test unitaire dans `tests/test_protocole.py` (`test_pseudo_invalide_court_ou_accent`) a été corrigé pour vérifier explicitement le rejet d'un pseudo dépassant 20 caractères (`"A" * 21`), confirmant la conformité des 28 tests automatisés.

