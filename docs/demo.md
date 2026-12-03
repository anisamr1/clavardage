# Guide de démonstration et présentation orale — `CLAVARDAGE/1`

## 1. Préparation de l'environnement (avant la démo)

1. Se placer dans le dépôt et vérifier l'état du projet :
   ```bash
   cd ~/clavardage
   python -m pytest -v

openssl req -x509 -newkey rsa:2048 -nodes -keyout cle.pem -out cert.pem -days 30 \
  -subj "/CN=localhost" -addext "subjectAltName=DNS:localhost,IP:127.0.0.1"
export CLAVARDAGE_JETON="$(python -c 'import secrets; print(secrets.token_urlsafe(16))')"
echo "$CLAVARDAGE_JETON"

python serveur.py --hote localhost --port 5000 --cert cert.pem --cle cle.pem

python client.py --hote localhost --port 5000 --pseudo Anis --tls --cafile cert.pem

python client.py --hote localhost --port 5000 --pseudo Ayoub --tls --cafile cert.pem

cd ~/clavardage
cat << 'EOF' >> docs/demo.md

## 3. Capture et analyse réseau avec Wireshark

* **Interface de capture :** `Adapter for loopback traffic capture` (ou `lo` / `npcap` loopback sur `127.0.0.1` / `localhost`).
* **Filtre d'affichage :** `tcp.port == 5000`
* **Ce qu'on observe :**
  * Poignée de main TCP (`SYN`, `SYN-ACK`, `ACK`) suivie de la négociation `TLSv1.2` / `TLSv1.3` (`Client Hello`, `Server Hello`, `Certificate`, `Application Data`).
  * Les charges utiles applicatives (`login`, `message`, `prive`, `CLAVARDAGE_JETON`) sont chiffrées dans les trames `Application Data` (contrairement à une connexion non chiffrée où le JSON en clair serait visible).

---

## 4. Répartition de la présentation orale (10 minutes)

* **Anis (5 min) :** architecture client-serveur, protocole `CLAVARDAGE/1`, délimitation `\n` (`LecteurLignes`), gestion multi-fils (`Salon`, verrous `threading.Lock`) et revue de code.
* **Ayoub (5 min) :** sécurité (`CLAVARDAGE_JETON` avec `hmac.compare_digest`, TLS, `serveur.log`), client CLI et reconnexion automatique, résultats `pytest` (`28/28`) et démonstration Wireshark (`tcp.port == 5000`).
