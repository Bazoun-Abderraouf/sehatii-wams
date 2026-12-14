# Fiches par portable : une page par machine

*English version: [LAPTOP_CARDS.en.md](LAPTOP_CARDS.en.md).*

Ces fiches sont la version courte de [DEPLOYMENT.md](DEPLOYMENT.md), partie B. Chaque opérateur ne lit que sa fiche. En cas de problème, consultez le tableau de dépannage de DEPLOYMENT.md (partie C).

Avec seulement deux PC, suivez plutôt [TWO_PC_SETUP.fr.md](TWO_PC_SETUP.fr.md).

## Avant le jour J (à la maison, avec une bonne connexion)

Chaque portable télécharge ce dont il a besoin **la veille** : les paquets Python (`setup`) et, sur L1, Docker Desktop et les images Docker. Le jour J, le point d'accès peut être lent ou limité en données.

| Portable | Système | Service | Port(s) | Opérateur |
|---|---|---|---|---|
| L1, infra | Windows + Docker Desktop | Consul, RabbitMQ, Traefik (Docker) | 80, 8080, 8500, 5672, 15672 | le présentateur (recommandé : le portable de Djamel Eddine, où cette configuration a déjà passé le test complet) |
| L2 | Windows | auth-service | 8001 | |
| L3 | Windows | directory-service + sa réplique | 8002, 8012 | |
| L4 | Windows | booking-service | 8003 | |
| L5 | Windows | notification-service (API + worker) | 8004 | |
| L6 | Windows | ui-service | 8000 | |

**Deux secrets, écrits sur une seule feuille et partagés par le groupe :**
- le **mot de passe RabbitMQ** : L1 le choisit, L4 et L5 le saisissent ;
- l'**e-mail et le mot de passe de l'administrateur** : L2 les saisit, L1 les utilise pour le seed. E-mail suggéré : `admin@sehatii.demo`.

Uniquement des lettres et des chiffres.

**Le jour J :** tous les portables rejoignent **le même point d'accès** (un téléphone ou un routeur, pas le Wi-Fi de l'université), puis suivent leur fiche. Ordre de démarrage : **L1, L2, L3, L4, L5, L6**. Attendre la ligne « listening » du portable précédent avant de lancer le suivant.

---

## L1 : infrastructure (Windows, Docker Desktop)

L1 est aussi le meilleur portable pour le présentateur : le site, Consul, Traefik et RabbitMQ sont tous ouverts dans son navigateur.

**La veille**

1. **Docker Desktop :** installé et affichant « Engine running ». S'il manque : `winget install -e --id Docker.DockerDesktop`, redémarrer, lancer Docker Desktop, et accepter l'installation de WSL qu'il demande. C'est un gros téléchargement ; à faire ce soir.
2. **Python et Git :** `winget install -e --id Python.Python.3.13` et `winget install -e --id Git.Git`, puis rouvrir PowerShell.
3. **Le code, les images et les paquets Python des scripts :**
   ```powershell
   git clone https://github.com/Bazoun-Abderraouf/sehatii-wams.git
   cd sehatii-wams
   docker compose -f infra\docker-compose.infra.yml pull
   py -3.13 -m venv .venv-scripts
   .\.venv-scripts\Scripts\python.exe -m pip install requests
   ```
4. **La règle de pare-feu,** dans PowerShell « Exécuter en tant qu'administrateur » :
   ```powershell
   New-NetFirewallRule -DisplayName "Sehatii infra" -Direction Inbound -Protocol TCP -LocalPort 80,8080,8500,5672,15672 -Action Allow
   ```

**Le jour J** (dans le dossier `sehatii-wams`, PowerShell normal)

1. Lancer Docker Desktop et attendre « Engine running ».
2. Démarrer l'infrastructure :
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\infra\start-infra.ps1
   ```
   La première fois, il demande le mot de passe RabbitMQ, puis l'e-mail et le mot de passe de l'administrateur (ceux de la feuille). À la fin, il affiche **IP-L1** et les quatre adresses. Donner IP-L1 à tout le monde.
3. Ouvrir les quatre adresses dans le navigateur : le site, Consul, Traefik, RabbitMQ (utilisateur `sehatii`).
4. Quand L2 à L6 sont tous verts dans Consul, lancer le seed et les tests :
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\run_checks.ps1 -InfraIp <IP-L1> -Seed
   ```
   Résultats attendus : `SMOKE SUMMARY: 15 passed, 0 failed`, `ALL PASSING: yes` et `DISTINCT HOSTS: 5`. Les sorties sont enregistrées dans `docs\deployment-proof\`.
5. Pour retester plus tard, par exemple en direct à la fin de la démo, lancer la même commande **sans** `-Seed`.

**À la fin :** `docker compose -f infra\docker-compose.infra.yml down`.

**Si L1 est plutôt un portable Linux** (Fedora avec Docker Engine) : les commandes bash sont dans DEPLOYMENT.md, parties B1, B2 et B5.

---

## L2 : auth-service (Windows)

**La veille** (PowerShell normal, puis PowerShell en administrateur pour le pare-feu)

```powershell
git clone https://github.com/Bazoun-Abderraouf/sehatii-wams.git
cd sehatii-wams\services\auth_service
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```

En administrateur :

```powershell
New-NetFirewallRule -DisplayName "Sehatii auth" -Direction Inbound -Protocol TCP -LocalPort 8001 -Action Allow
```

**Le jour J**

1. `ipconfig`, puis prendre l'adresse IPv4 de la carte Wi-Fi. C'est **mon-ip**.
2. `powershell -ExecutionPolicy Bypass -File ..\..\scripts\netcheck.ps1 -InfraIp <IP-L1>`. Toutes les lignes doivent afficher `OK`.
3. `powershell -ExecutionPolicy Bypass -File .\run.ps1 -InfraIp <IP-L1> -MyIp <mon-ip>`.
4. Au premier lancement, il demande l'**e-mail et le mot de passe de l'administrateur** (ceux de la feuille). Attendre `auth-service listening on 0.0.0.0:8001`.

**Garder la fenêtre ouverte.** La fermer arrête le service.

---

## L3 : directory-service et sa réplique (Windows)

**La veille :** comme L2, dans `services\directory_service`. La règle de pare-feu (en administrateur) :

```powershell
New-NetFirewallRule -DisplayName "Sehatii directory" -Direction Inbound -Protocol TCP -LocalPort 8002,8012 -Action Allow
```

**Le jour J**

1. `ipconfig` → **mon-ip** ; netcheck comme sur L2.
2. Première fenêtre : `powershell -ExecutionPolicy Bypass -File .\run.ps1 -InfraIp <IP-L1> -MyIp <mon-ip>`. Attendre `listening on 0.0.0.0:8002`.
3. Deuxième fenêtre, dans le même dossier : `powershell -ExecutionPolicy Bypass -File .\run.ps1 -InfraIp <IP-L1> -MyIp <mon-ip> -Port 8012`.

**Pendant la démo :** on vous demandera d'appuyer sur **Ctrl+C dans la deuxième fenêtre** (la réplique s'arrête), puis de relancer la même commande.

---

## L4 : booking-service (Windows)

**La veille :** comme L2, dans `services\booking_service`. La règle de pare-feu : port **8003** (`-DisplayName "Sehatii booking"`).

**Le jour J :** `ipconfig` → **mon-ip** ; netcheck ; puis `powershell -ExecutionPolicy Bypass -File .\run.ps1 -InfraIp <IP-L1> -MyIp <mon-ip>`. Au premier lancement, il demande le **mot de passe RabbitMQ** (celui de la feuille).

---

## L5 : notification-service, API et worker (Windows)

**La veille :** comme L2, dans `services\notification_service`. La règle de pare-feu : port **8004** (`-DisplayName "Sehatii notification"`).

**Le jour J :** `ipconfig` → **mon-ip** ; netcheck ; puis `powershell -ExecutionPolicy Bypass -File .\run.ps1 -InfraIp <IP-L1> -MyIp <mon-ip>`. Il demande le **mot de passe RabbitMQ**. Attendre `worker ready: queue notifications.appointments ...`.

**Pendant la démo :** on vous demandera d'appuyer sur **Ctrl+C** (l'API et le worker s'arrêtent), puis de relancer la même commande.

---

## L6 : ui-service (Windows)

**La veille :** comme L2, dans `services\ui_service`. La règle de pare-feu : port **8000** (`-DisplayName "Sehatii ui"`).

**Le jour J :** `ipconfig` → **mon-ip** ; netcheck ; puis `powershell -ExecutionPolicy Bypass -File .\run.ps1 -InfraIp <IP-L1> -MyIp <mon-ip>`. Il ne demande rien. Attendre `listening on 0.0.0.0:8000`.

Le site est `http://<IP-L1>/`, ouvert depuis n'importe quel portable ou téléphone du point d'accès (il passe par Traefik sur L1). Toujours utiliser exactement cette adresse, pas un autre nom : la protection CSRF la vérifie.

---

## Si le réseau change (répétition à la maison, démo à l'université)

Rien à modifier : relancer les mêmes commandes avec les nouvelles IP. Sur L1, `docker compose -f infra\docker-compose.infra.yml down`, puis relancer `start-infra.ps1`. Chaque service se réenregistre avec sa nouvelle IP. Les données (médecins et patients) restent sur chaque portable, et le seed peut être relancé sans risque.
