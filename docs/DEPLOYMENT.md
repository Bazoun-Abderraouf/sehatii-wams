# Sehatii WAMS: deployment guide

This guide follows the five steps of the brief: (1) prepare the servers, (2) start the broker and the registry, (3) deploy the microservices, (4) configure the reverse proxy, (5) test the asynchronous communication.

Part A runs everything on one machine with Docker Compose. Part B deploys one service per laptop. Part C is the troubleshooting table.

---

## Part A: single machine (Docker Compose)

Tested on Linux with Docker Engine and the compose plugin. On Fedora, the `,Z` on the Traefik bind mount is what makes SELinux accept it.

### A1. Prepare the server

```bash
git clone https://github.com/Bazoun-Abderraouf/sehatii-wams.git ~/sehatii-wams   # or: cd ~/sehatii-wams && git pull
cd ~/sehatii-wams
cp infra/.env.example infra/.env
nano infra/.env      # set RABBITMQ_PASSWORD, FIRST_ADMIN_EMAIL, FIRST_ADMIN_PASSWORD, DJANGO_SECRET_KEY (letters and digits only)
```

Ports 80, 8080, 8500, 15672 and 5672 must be free on the machine.

### A2 to A4. Broker, registry, services, reverse proxy

One command starts Consul, RabbitMQ, Traefik, auth, directory (two instances), booking, notification (API and worker) and ui:

```bash
cd ~/sehatii-wams/infra
docker compose up -d --build
docker compose ps          # every container "Up"
```

Wait about 30 seconds: each service migrates its database, fetches the public key, registers in Consul, and Traefik picks up the routes.

- UI: http://localhost
- Consul: http://localhost:8500 (every service green; `directory` has two instances)
- Traefik dashboard: http://localhost:8080 (routers `auth`, `directory`, `booking`, `notification`, `ui`)
- RabbitMQ: http://localhost:15672 (user `sehatii`, the password from `infra/.env`)

### A5. Demo data and tests

```bash
cd ~/sehatii-wams
python3 -m venv .venv-scripts && .venv-scripts/bin/pip install requests
set -a; . infra/.env; set +a      # loads FIRST_ADMIN_EMAIL / FIRST_ADMIN_PASSWORD into this shell
.venv-scripts/bin/python scripts/seed_demo.py --gateway http://localhost --admin-email "$FIRST_ADMIN_EMAIL" --admin-password "$FIRST_ADMIN_PASSWORD"
.venv-scripts/bin/python scripts/smoke_test.py --gateway http://localhost --consul http://localhost:8500
.venv-scripts/bin/python scripts/check_deployment.py --consul http://localhost:8500 --traefik http://localhost:8080
```

Expected: `SMOKE SUMMARY: 15 passed, 0 failed`.

Asynchronous communication, by hand:

```bash
cd ~/sehatii-wams/infra
docker compose stop notification-worker
# book an appointment in the UI; after ~5 s the RabbitMQ UI (Queues) shows 1 message "Ready" in notifications.appointments
docker compose start notification-worker
# the message is consumed; the notification appears in the UI (badge)
```

Useful commands: `docker compose logs --tail=80 <service>`, `docker compose restart <service>`, `docker compose down` (keeps the data), `docker compose down -v` (deletes all data, including the JWT keys and the admin).

---

## Part B: multi-server (one service per laptop)

### B0. The map

| Laptop | OS | Runs | Ports to open |
|---|---|---|---|
| L1, infra | Windows with Docker Desktop (or Fedora with Docker Engine) | Docker: Consul, RabbitMQ, Traefik (`infra/docker-compose.infra.yml`) | 80, 8080, 8500, 8600/udp, 5672, 15672 |
| L2 | Windows | auth-service | 8001 |
| L3 | Windows | directory-service, instance 1 (8002) and its replica (8012) | 8002, 8012 |
| L4 | Windows | booking-service | 8003 |
| L5 | Windows | notification-service API and worker | 8004 |
| L6 | Windows | ui-service | 8000 |

Why the directory replica sits on L3: the two instances must share one database, otherwise a doctor created through one instance would be unknown to the other (decision WD-21). Every microservice still runs on its own machine.

All laptops join the **same Wi-Fi: a phone hotspot or your own router**, not the university Wi-Fi (it usually blocks traffic between clients).

Start order: L1, then L2 (auth), then L3 (directory), L4 (booking), L5 (notification), L6 (ui). Services retry for 60 seconds, so a few seconds of overlap are fine.

### B1. Prepare the servers (every laptop)

**Find this laptop's IP.**
- Windows: `ipconfig`, the "IPv4 Address" of the "Wireless LAN adapter Wi-Fi" (for example `192.168.43.25`).
- Linux: `hostname -I` (the first address) or `ip -4 addr show`.

Write every laptop's IP on paper. Below, `<L1-ip>` is the infra laptop's IP and `<my-ip>` the current laptop's IP.

**Windows laptops (L2 to L5), PowerShell "Run as administrator":**

```powershell
Get-NetConnectionProfile                     # note the InterfaceAlias, usually "Wi-Fi"
Set-NetConnectionProfile -InterfaceAlias "Wi-Fi" -NetworkCategory Private
New-NetFirewallRule -DisplayName "Sehatii auth" -Direction Inbound -Protocol TCP -LocalPort 8001 -Action Allow   # L2
New-NetFirewallRule -DisplayName "Sehatii directory" -Direction Inbound -Protocol TCP -LocalPort 8002,8012 -Action Allow   # L3
New-NetFirewallRule -DisplayName "Sehatii booking" -Direction Inbound -Protocol TCP -LocalPort 8003 -Action Allow   # L4
New-NetFirewallRule -DisplayName "Sehatii notification" -Direction Inbound -Protocol TCP -LocalPort 8004 -Action Allow   # L5
```

Run only the rule line for that laptop. Install Python and Git if missing (a normal PowerShell is fine):

```powershell
winget install -e --id Python.Python.3.13
winget install -e --id Git.Git
```

Close and reopen PowerShell after installing, so `py` and `git` are on the PATH.

**A Linux laptop** (optional: any service can also run on Linux, with `setup.sh` and `run.sh`; Arch shown):

```bash
sudo pacman -S --needed python git
# if a firewall is active (ufw or firewalld), open the service's port; Arch has none by default
```

**Windows infra laptop (L1):** Docker Desktop running, Python 3.13 and Git; firewall rule in an administrator PowerShell:

```powershell
New-NetFirewallRule -DisplayName "Sehatii infra" -Direction Inbound -Protocol TCP -LocalPort 80,8080,8500,5672,15672 -Action Allow
```

Then `infra\start-infra.ps1` does step B2, and `scripts\run_checks.ps1 -InfraIp <L1-ip> -Seed` does step B5 (see [LAPTOP_CARDS.en.md](LAPTOP_CARDS.en.md), card L1). The bash commands below are for a Fedora L1.

**Fedora infra laptop (L1):**

```bash
sudo firewall-cmd --add-port={80,8080,8500,5672,15672}/tcp --add-port=8600/udp
```

This lasts until the next reboot, on purpose.

**Get the code on every laptop.** Either the repository is public on demo day:

```bash
git clone https://github.com/Bazoun-Abderraouf/sehatii-wams.git
```

or it stays private: download the ZIP once (GitHub, Code, Download ZIP), copy it with a USB key, and unzip it. Below, the commands start inside the `sehatii-wams` folder.

**Check the network from each service laptop (after B2):**

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\netcheck.ps1 -InfraIp <L1-ip>     # Windows
```
```bash
./scripts/netcheck.sh <L1-ip>                                                       # Linux
```

Every line must say `OK` (ports 8500, 5672, 80, 8080 on L1).

### B2. Start the broker and the registry (L1)

```bash
cd ~/sehatii-wams/infra
cp .env.example .env && nano .env      # RABBITMQ_PASSWORD is the one that matters here (letters and digits)
docker compose -f docker-compose.infra.yml up -d
docker compose -f docker-compose.infra.yml ps
```

Consul answers on `http://<L1-ip>:8500`, RabbitMQ on `http://<L1-ip>:15672`, Traefik's dashboard on `http://<L1-ip>:8080`.

### B3. Deploy the microservices (L2 to L6)

On each laptop, in its service folder: `setup` once, then `run`. The first `run` asks for the secrets it needs and writes `.env`; later runs reuse it. Keep the window open: closing it stops the service.

**L2, auth (Windows):**
```powershell
cd sehatii-wams\services\auth_service
powershell -ExecutionPolicy Bypass -File .\setup.ps1
powershell -ExecutionPolicy Bypass -File .\run.ps1 -InfraIp <L1-ip> -MyIp <my-ip>
```
It asks for the first admin's email and password, and creates the RSA key pair in `keys\` on its first run. The private key never leaves this laptop.

**L3, directory, two instances (Windows, two PowerShell windows):**
```powershell
cd sehatii-wams\services\directory_service
powershell -ExecutionPolicy Bypass -File .\setup.ps1
powershell -ExecutionPolicy Bypass -File .\run.ps1 -InfraIp <L1-ip> -MyIp <my-ip>
```
When it prints "listening", open a second window:
```powershell
cd sehatii-wams\services\directory_service
powershell -ExecutionPolicy Bypass -File .\run.ps1 -InfraIp <L1-ip> -MyIp <my-ip> -Port 8012
```

**L4, booking (Windows):**
```powershell
cd sehatii-wams\services\booking_service
powershell -ExecutionPolicy Bypass -File .\setup.ps1
powershell -ExecutionPolicy Bypass -File .\run.ps1 -InfraIp <L1-ip> -MyIp <my-ip>
```
It asks for the RabbitMQ password (the `RABBITMQ_PASSWORD` of L1's `infra/.env`).

**L5, notification API + worker (Windows):**
```powershell
cd sehatii-wams\services\notification_service
powershell -ExecutionPolicy Bypass -File .\setup.ps1
powershell -ExecutionPolicy Bypass -File .\run.ps1 -InfraIp <L1-ip> -MyIp <my-ip>
```
It asks for the RabbitMQ password. The worker starts with the API ("worker ready: queue notifications.appointments ...") and stops with it.

**L6, ui (Windows):**
```powershell
cd sehatii-wams\services\ui_service
powershell -ExecutionPolicy Bypass -File .\setup.ps1
powershell -ExecutionPolicy Bypass -File .\run.ps1 -InfraIp <L1-ip> -MyIp <my-ip>
```
It asks nothing: the ui has no secret to share with the other laptops.

**Any service on a Linux laptop** (optional):
```bash
cd sehatii-wams/services/<name>_service
./setup.sh
./run.sh <L1-ip> <my-ip> [port]
```

### B4. Configure the reverse proxy

Nothing to edit: each service registers itself in Consul with its laptop's IP and the Traefik tags of its route, and Traefik's Consul Catalog provider creates the routes within 5 seconds. Check on L1:

```bash
curl http://<service-ip>:<port>/health/          # from L1, for each service: {"status": "ok", ...}
```

- Consul (`http://<L1-ip>:8500`): auth, directory (2 instances), booking, notification, ui, all green, each with its laptop's IP.
- Traefik (`http://<L1-ip>:8080`, HTTP Routers): the five routers; HTTP Services, `directory@consulcatalog`: two servers.
- The UI: `http://<L1-ip>/` from any laptop or phone on the network.

### B5. Seed, test, prove (from L1)

```bash
cd ~/sehatii-wams
python3 -m venv .venv-scripts && .venv-scripts/bin/pip install requests      # once
.venv-scripts/bin/python scripts/seed_demo.py --gateway http://<L1-ip> --admin-email <admin email> --admin-password <admin password>
.venv-scripts/bin/python scripts/smoke_test.py --gateway http://<L1-ip> --consul http://<L1-ip>:8500 | tee docs/deployment-proof/smoke_test.txt
.venv-scripts/bin/python scripts/check_deployment.py --consul http://<L1-ip>:8500 --traefik http://<L1-ip>:8080
```

Expected: `SMOKE SUMMARY: 15 passed, 0 failed`, `ALL PASSING: yes` and `DISTINCT HOSTS: 5` (L2 to L6; L3 carries the two directory instances). `check_deployment.py` writes its output to `docs/deployment-proof/`.

Asynchronous communication test: on L5 press Ctrl+C (API and worker stop), book in the UI (the booking still works), look at RabbitMQ's Queues page (1 message ready), start L5 again with the same `run.ps1` command: the message is consumed and the notification appears.

### B6. Proof package (`docs/deployment-proof/`)

- `check_deployment_<timestamp>.txt` and `smoke_test.txt`;
- screenshots: Consul services with their IPs, Traefik routers and the `directory` service with its two servers, the RabbitMQ queue and exchange (and one message waiting while the worker is stopped);
- each laptop's `ipconfig` or `ip addr` and its service window (a screenshot or text);
- one photo of the laptops running;
- `README.md` mapping laptop -> service -> IP (template in that folder).

---

## Part C: troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| A service is "critical" in Consul but runs | L1 can't reach its port: firewall, or the wrong `-MyIp` | open the port (Windows rule, Private profile); `curl http://<ip>:<port>/health/` from L1; run again with the right `-MyIp` |
| A POST in the UI gives 403 CSRF | the gateway origin is missing from `PUBLIC_ORIGINS` | `run.sh` sets `http://<L1-ip>`: open the UI with exactly `http://<L1-ip>/`, not another name |
| booking or notification: `ACCESS_REFUSED` | wrong RabbitMQ password, or `guest` used remotely | delete that service's `.env` and run again with the `RABBITMQ_PASSWORD` of L1's `infra/.env` |
| A service starts but every call is 401 | the public key wasn't fetched (auth not up yet) | start auth first; restart the service (it fetches the key at start-up) |
| Traefik 404 on `/api/...` | the route isn't registered yet, or wrong tags | Traefik dashboard, HTTP Routers; Consul, the service's tags |
| Traefik "Bad Gateway" / can't reach a laptop | Docker NAT or the laptop's firewall | from L1: `curl http://<ip>:<port>/health/` and `docker exec $(docker ps -qf name=traefik) wget -qO- http://<ip>:<port>/health/` |
| Laptops can't reach each other | Wi-Fi client isolation | phone hotspot or your own router |
| "database is locked" | the SQLite options are missing | they are in `libs/sehatii_common/conf.py`; don't run two copies of the same service from two folders |
| Volume permission denied on Fedora | SELinux | `:Z` on bind mounts (already in the compose files) |
| PowerShell won't run the script | execution policy | `powershell -ExecutionPolicy Bypass -File .\run.ps1 ...` |
| `python` / `py` not found on Windows | PATH | reopen PowerShell; `winget install -e --id Python.Python.3.13`; or the python.org installer with "Add to PATH" |
| Wrong times shown | time zone | `TZ_NAME=Africa/Algiers` (the default) |
| A run asks nothing and uses old secrets | `.env` exists from an earlier run | delete the service's `.env` to start over (auth: keep `keys\`, or every service must fetch the new public key) |
| Port already in use | an old instance still runs | close its window, or `netstat -ano | findstr :8002` then `taskkill /PID <pid> /F` (Windows); `ss -ltnp | grep 8002` (Linux) |

Reset a laptop completely: stop the service, delete `db.sqlite3*`, `.env` and (auth only) `keys\` in the service folder, then `run` again. On L1: `docker compose -f docker-compose.infra.yml down` (Consul forgets the registrations; restart the services so they register again).
