# Artimets — coque Android (test sur téléphone)

Application Android (Capacitor) qui **charge l'application web Artimets depuis votre PC** via le Wi-Fi local. Ce n'est
pas une application autonome : le PC doit être allumé, Docker démarré et le téléphone sur le même Wi-Fi.

L'APK fourni est signé avec la clé de **débogage** : il sert aux tests, pas à une publication sur le Play Store.

## Utiliser l'APK

1. Démarrer la pile en mode réseau local (PowerShell, à la racine du dépôt) :
   ```powershell
   $env:LAN_IP = "10.241.94.143"     # adresse IPv4 Wi-Fi du PC (commande ipconfig)
   docker compose -f docker-compose.yml -f docker-compose.lan.yml up -d
   ```
2. Autoriser les ports 5173 et 8010 dans le pare-feu Windows (PowerShell **administrateur**, une seule fois) :
   ```powershell
   New-NetFirewallRule -DisplayName "Artimets dev (telephone)" -Direction Inbound -Action Allow -Protocol TCP -LocalPort 5173,8010 -RemoteAddress LocalSubnet -Profile Private,Public,Domain
   ```
3. Sur le téléphone, vérifier que `http://10.241.94.143:5173` s'ouvre dans le navigateur, puis installer `dist/Artimets-test.apk`
   (autoriser « Installer des applications inconnues »).

Retour à la configuration normale : `docker compose up -d` (sans le fichier `docker-compose.lan.yml`) et suppression de la règle :
`Remove-NetFirewallRule -DisplayName "Artimets dev (telephone)"`.

## Si l'adresse IP du PC change

L'adresse est écrite dans l'APK (`capacitor.config.json`, `server.url`). Après changement : modifier cette valeur, puis
```powershell
cd mobile
npx cap sync android
$env:JAVA_HOME = "$env:LOCALAPPDATA\jdk21-temurin\extracted\jdk-21.0.13+9"   # JDK 21 complet (pas celui d'IntelliJ)
cd android
.\gradlew.bat assembleDebug
copy app\build\outputs\apk\debug\app-debug.apk ..\dist\Artimets-test.apk
```
Prérequis : JDK 21 complet (Temurin) et SDK Android 35.
