# Fiches par portable : une page par machine

*English version: [LAPTOP_CARDS.en.md](LAPTOP_CARDS.en.md).*

Ces fiches sont la version courte de [DEPLOYMENT.md](DEPLOYMENT.md), partie B. Chaque opérateur ne lit que sa fiche. En cas de problème, consultez le tableau de dépannage de DEPLOYMENT.md (partie C).

## Avant le jour J (à la maison, avec une bonne connexion)

Chaque portable télécharge ce dont il a besoin **la veille** : les paquets Python (`setup`) et, sur L1, les images Docker. Le jour J, le point d'accès peut être lent ou limité en données.

| Portable | Système | Service | Port(s) | Opérateur |
|---|---|---|---|---|
| L1, infra | Fedora | Consul, RabbitMQ, Traefik (Docker) | 80, 8080, 8500, 5672, 15672 | Abderraouf |
| L2 | Windows | auth-service | 8001 | |
| L3 | Windows | directory-service + sa réplique | 8002, 8012 | |
| L4 | Windows | booking-service | 8003 | |
| L5 | Windows | notification-service (API + worker) | 8004 | |
| L6 | Arch Linux | ui-service | 8000 | |

**Deux secrets, écrits sur une seule feuille et partagés par le groupe :**
- le **mot de passe RabbitMQ** : L1 le choisit, L4 et L5 le saisissent ;
- l'**e-mail et le mot de passe de l'administrateur** : L2 les saisit, L1 les utilise pour le seed. E-mail suggéré : `admin@sehatii.demo`.

Uniquement des lettres et des chiffres.

**Le jour J :** tous les portables rejoignent **le même point d'accès** (un téléphone ou un routeur, pas le Wi-Fi de l'université), puis suivent leur fiche. Ordre de démarrage : **L1, L2, L3, L4, L5, L6**. Attendre la ligne « listening » du portable précédent avant de lancer le suivant.

---

## L1 : infrastructure (Fedora)

**La veille**

```bash
git clone https://github.com/Bazoun-Abderraouf/sehatii-wams.git ~/sehatii-wams
cd ~/sehatii-wams/infra
cp .env.example .env && nano .env      # RABBITMQ_PASSWORD, FIRST_ADMIN_EMAIL, FIRST_ADMIN_PASSWORD (ceux de la feuille), DJANGO_SECRET_KEY
docker compose -f docker-compose.infra.yml pull
cd ~/sehatii-wams && python3 -m venv .venv-scripts && .venv-scripts/bin/pip install requests
```

**Le jour J**

1. Trouver son IP : `hostname -I` (la première adresse). L'écrire sur la feuille comme **IP-L1** et la donner à tout le monde.
2. Ouvrir le pare-feu (valable jusqu'au prochain redémarrage) :
   ```bash
   sudo firewall-cmd --add-port={80,8080,8500,5672,15672}/tcp --add-port=8600/udp
   ```
3. Démarrer l'infrastructure :
   ```bash
   cd ~/sehatii-wams/infra && docker compose -f docker-compose.infra.yml up -d && docker compose -f docker-compose.infra.yml ps
   ```
4. Ouvrir dans le navigateur : Consul `http://<IP-L1>:8500`, Traefik `http://<IP-L1>:8080`, RabbitMQ `http://<IP-L1>:15672` (utilisateur `sehatii`).
5. Quand L2 à L6 sont tous verts dans Consul, lancer le seed et les tests :
   ```bash
   cd ~/sehatii-wams && set -a && . infra/.env && set +a
   .venv-scripts/bin/python scripts/seed_demo.py --gateway http://<IP-L1> --admin-email "$FIRST_ADMIN_EMAIL" --admin-password "$FIRST_ADMIN_PASSWORD"
   .venv-scripts/bin/python scripts/smoke_test.py --gateway http://<IP-L1> --consul http://<IP-L1>:8500 | tee docs/deployment-proof/smoke_test.txt
   .venv-scripts/bin/python scripts/check_deployment.py --consul http://<IP-L1>:8500 --traefik http://<IP-L1>:8080
   ```
   Résultats attendus : `SMOKE SUMMARY: 15 passed, 0 failed`, `ALL PASSING: yes` et `DISTINCT HOSTS: 5`.

**À la fin :** `docker compose -f docker-compose.infra.yml down`.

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

## L6 : ui-service (Arch Linux)

**La veille**

```bash
sudo pacman -S --needed python git
git clone https://github.com/Bazoun-Abderraouf/sehatii-wams.git ~/sehatii-wams
cd ~/sehatii-wams/services/ui_service && ./setup.sh
```

**Le jour J**

1. `hostname -I` → **mon-ip**.
2. `~/sehatii-wams/scripts/netcheck.sh <IP-L1>`. Toutes les lignes doivent afficher `OK`.
3. `./run.sh <IP-L1> <mon-ip>`. Attendre `listening on 0.0.0.0:8000`.

Le site est `http://<IP-L1>/`, ouvert depuis n'importe quel portable ou téléphone du point d'accès (il passe par Traefik sur L1). Toujours utiliser exactement cette adresse, pas un autre nom : la protection CSRF la vérifie.

---

## Si le réseau change (répétition à la maison, démo à l'université)

Rien à modifier : relancer les mêmes commandes avec les nouvelles IP. Sur L1, `docker compose ... down` puis `up -d`. Chaque service se réenregistre avec sa nouvelle IP. Les données (médecins et patients) restent sur chaque portable, et le seed peut être relancé sans risque.
