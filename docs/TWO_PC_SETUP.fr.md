# Déploiement sur deux PC

*English version: [TWO_PC_SETUP.en.md](TWO_PC_SETUP.en.md).*

Ce guide fait tourner Sehatii sur **deux PC Windows** au lieu de six portables. Le code est le même ; seul le placement des services change. Le déroulé de la démo est dans [DEMO_SCRIPT.fr.md](DEMO_SCRIPT.fr.md) (mode C) ; les slides de cette version sont `docs/presentation/presentation_2pc_fr.pptx` (et `.pdf`, anglais : `presentation_2pc_en`).

## La répartition

| PC | Ce qui tourne | Ports |
|---|---|---|
| **PC1** (le portable du présentateur) | Consul, RabbitMQ, Traefik (Docker Desktop) ; **auth-service** ; **ui-service** | 80, 8080, 8500, 5672, 15672 ; 8001 ; 8000 |
| **PC2** | **directory-service** et sa réplique ; **booking-service** ; **notification-service** et son worker | 8002 et 8012 ; 8003 ; 8004 |

Pourquoi ce découpage : chaque réservation traverse le réseau. L'interface (PC1) passe par Traefik (PC1) vers booking (PC2) ; booking lit le médecin dans directory (PC2), trouvé via Consul (PC1) ; booking publie dans RabbitMQ (PC1) ; le worker (PC2) consomme depuis RabbitMQ (PC1). Les deux pannes de la démo (le worker, la réplique) se font sur PC2, pendant que PC1 continue de servir le site.

Ce qu'il faut dire honnêtement si le jury demande : « Le sujet demande un service par serveur ; aujourd'hui nous avons deux machines, donc les services sont répartis sur deux hôtes. Le code ne change pas : chaque service se lance indépendamment avec `run.ps1`, et le guide `LAPTOP_CARDS` décrit le déploiement à un service par portable. »

## La feuille (les secrets)

Les mêmes trois valeurs que d'habitude : le **mot de passe RabbitMQ**, l'**e-mail** et le **mot de passe de l'administrateur**. Elles sont déjà dans `infra\.env` sur PC1 (écrit par `start-infra.ps1` au premier lancement).

- **PC1** ne demande rien : le lanceur lit `infra\.env`.
- **PC2** demande **une seule fois** le mot de passe RabbitMQ (au premier lancement). Lettres et chiffres uniquement.

## La veille (ou au moins une heure avant)

### PC1

Normalement déjà fait (le dossier `wams\clean`, Docker Desktop, les environnements de tous les services). À vérifier :

1. Le dépôt est à jour :
   ```powershell
   cd "C:\Users\djamel\Documents\New fool\wams\clean"
   git pull
   ```
2. Les environnements d'auth et d'ui existent (`services\auth_service\.venv` et `services\ui_service\.venv`). Sinon :
   ```powershell
   foreach ($s in "auth","ui") { powershell -ExecutionPolicy Bypass -File ".\services\${s}_service\setup.ps1" }
   ```
3. Les deux règles de pare-feu, dans PowerShell « Exécuter en tant qu'administrateur » :
   ```powershell
   New-NetFirewallRule -DisplayName "Sehatii infra" -Direction Inbound -Protocol TCP -LocalPort 80,8080,8500,5672,15672 -Action Allow
   New-NetFirewallRule -DisplayName "Sehatii services" -Direction Inbound -Protocol TCP -LocalPort 8000,8001 -Action Allow
   ```
   (Si « Sehatii infra » existe déjà, ne lancer que la deuxième ligne.)

### PC2

1. **Python 3.13 et Git** (s'ils manquent), puis rouvrir PowerShell :
   ```powershell
   winget install -e --id Python.Python.3.13
   winget install -e --id Git.Git
   ```
2. **Le code** (dans le dossier de votre choix, par exemple Documents) :
   ```powershell
   cd $env:USERPROFILE\Documents
   git clone https://github.com/Bazoun-Abderraouf/sehatii-wams.git
   cd sehatii-wams
   ```
3. **Les environnements des trois services** (quelques minutes, il faut Internet) :
   ```powershell
   foreach ($s in "directory","booking","notification") {
       Write-Host "=== setup $s ===" -ForegroundColor Cyan
       powershell -ExecutionPolicy Bypass -File ".\services\${s}_service\setup.ps1"
   }
   ```
4. **La règle de pare-feu**, dans PowerShell « Exécuter en tant qu'administrateur » :
   ```powershell
   New-NetFirewallRule -DisplayName "Sehatii services" -Direction Inbound -Protocol TCP -LocalPort 8002,8003,8004,8012 -Action Allow
   ```

## Le jour J, dans l'ordre

### 1. Le réseau

Les deux PC rejoignent **le même point d'accès** : un téléphone en partage de connexion, ou un routeur. Pas le Wi-Fi de l'université, qui isole souvent les appareils entre eux. Si Windows demande « Autoriser ce PC à être détectable », répondre oui (profil Privé).

### 2. PC1 : l'infrastructure

Docker Desktop lancé et « Engine running ». Puis, dans le dossier du dépôt :

```powershell
cd "C:\Users\djamel\Documents\New fool\wams\clean"
docker compose -f infra\docker-compose.yml down
powershell -ExecutionPolicy Bypass -File .\infra\start-infra.ps1
```

La première ligne arrête la version une-machine si elle tourne encore (sinon ses conteneurs se mélangeraient au déploiement ; ne rien craindre, les données restent). `start-infra.ps1` ne demande rien et affiche à la fin **l'IP de PC1** (« L1-ip »). La noter et la donner à PC2.

### 3. PC1 : auth et l'interface

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start-services.ps1 -InfraIp <IP-PC1> -Services auth,ui
```

Le lanceur vérifie que l'infrastructure répond, ouvre **une fenêtre par service** (titrées « Sehatii auth :8001 » et « Sehatii ui :8000 »), et attend que chacun réponde. Résultat attendu : `auth is up …`, `ui is up …`, puis `All started.`

### 4. PC2 : les services métier

Dans le dossier du dépôt sur PC2 :

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start-services.ps1 -InfraIp <IP-PC1> -Services directory,directory2,booking,notification
```

Au premier lancement, il demande **le mot de passe RabbitMQ** (celui de la feuille), une seule fois. Puis il ouvre quatre fenêtres, dans l'ordre : « Sehatii directory :8002 », « Sehatii directory2 :8012 », « Sehatii booking :8003 », « Sehatii notification :8004 ». Résultat attendu : quatre lignes `… is up …`, puis `All started.`

**Personne ne ferme ces fenêtres :** fermer une fenêtre arrête son service.

### 5. PC1 : les données et la vérification

Dans Consul (`http://<IP-PC1>:8500/ui/dc1/services`) : six services, tous verts ; `directory` a 2 instances. Puis :

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_checks.ps1 -InfraIp <IP-PC1> -Seed
```

Résultats attendus :

- `SEED DONE: 8 doctors, 3 patients.` (au premier lancement sur ces bases ; ensuite « exists » au lieu de « created », c'est normal) ;
- `SMOKE SUMMARY: 15 passed, 0 failed` ;
- `ALL PASSING: yes` ;
- **`DISTINCT HOSTS: 2`**, et dans la colonne ADDRESS : auth et ui avec l'IP de PC1, directory (deux fois), booking et notification avec l'IP de PC2.

Les sorties sont enregistrées dans `docs\deployment-proof\`.

### 6. La preuve (avant l'arrivée du jury)

- Captures : la page Services de Consul (tout vert), la page `directory` (2 instances, IP de PC2), Traefik HTTP Routers et le service `directory@consulcatalog` (2 serveurs), RabbitMQ (la file `notifications.appointments`, 1 consommateur).
- Sur chaque PC : `ipconfig` et les fenêtres des services (capture ou photo).
- Une photo des deux PC côte à côte.

### 7. La répétition

Une fois le déroulé complet de [DEMO_SCRIPT.fr.md](DEMO_SCRIPT.fr.md), en mode C. Ensuite, pendant la vraie démo, choisir d'autres heures de rendez-vous que pendant la répétition.

## Pendant la démo : ce qui change en mode C

| Étape | Qui | Quoi |
|---|---|---|
| 2 (Consul) | Présentateur | « Les services sont répartis sur deux machines » : montrer dans `directory` l'IP de PC2, et dans `auth` celle de PC1 |
| 9 (worker arrêté) | Opérateur de PC2 | **Ctrl+C dans la fenêtre « Sehatii notification :8004 »** (le worker s'arrête avec elle). Pour relancer : dans le dossier du dépôt sur PC2, `powershell -ExecutionPolicy Bypass -File .\scripts\start-services.ps1 -InfraIp <IP-PC1> -Services notification` |
| 10 (réplique arrêtée) | Opérateur de PC2 | **Ctrl+C dans la fenêtre « Sehatii directory2 :8012 »**. Pour relancer : la même commande avec `-Services directory2` |
| 12 (vérification) | Présentateur | `run_checks.ps1 -InfraIp <IP-PC1>` (sans `-Seed`) : `15 passed`, `DISTINCT HOSTS: 2` : « deux machines distinctes » |

## Si quelque chose coince

| Ce qu'on voit | Que faire |
|---|---|
| Le lanceur de PC2 dit `Cannot reach <IP-PC1> on port(s) …` | Les deux PC ne sont pas sur le même point d'accès, ou l'infrastructure n'est pas lancée sur PC1, ou la règle « Sehatii infra » manque sur PC1 |
| `No .venv for …` | Lancer le `setup.ps1` de ce service (section « La veille ») |
| `… did not answer within 3 minutes` | Lire les lignes rouges dans la fenêtre de ce service ; corriger, puis relancer le même lanceur (les services déjà en marche sont ignorés) |
| `ACCESS_REFUSED` dans la fenêtre booking ou notification | Mauvais mot de passe RabbitMQ : fermer cette fenêtre, renommer le `.env` de ce service en `.env.old`, relancer le lanceur avec ce service |
| Un service de PC2 reste rouge dans Consul | La règle « Sehatii services » manque sur PC2, ou l'IP a changé : relancer le lanceur (il redétecte l'IP) |
| Toutes les API répondent 401 | Un service a démarré avant auth : le relancer (Ctrl+C dans sa fenêtre, puis le lanceur avec ce service) |
| Un formulaire donne 403 | Ouvrir le site avec exactement `http://<IP-PC1>/` |
| Le réseau est perdu | Mode B sur PC1 : `docker compose -f infra\docker-compose.infra.yml down`, puis `docker compose -f infra\docker-compose.yml up -d` (voir le déroulé de la démo) |

## Après

- PC2 : Ctrl+C dans chaque fenêtre de service.
- PC1 : Ctrl+C dans les fenêtres auth et ui, puis `docker compose -f infra\docker-compose.infra.yml down`.
