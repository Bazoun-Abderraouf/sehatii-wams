# Laptop cards: one page per machine

*Version française : [LAPTOP_CARDS.fr.md](LAPTOP_CARDS.fr.md).*

These cards are the short version of [DEPLOYMENT.md](DEPLOYMENT.md), part B. Each operator reads only their own card. When something goes wrong, use DEPLOYMENT.md's troubleshooting table (part C).

With only two PCs, follow [TWO_PC_SETUP.en.md](TWO_PC_SETUP.en.md) instead.

## Before the day (at home, with a good internet connection)

Every laptop downloads what it needs **the day before**: the Python packages (`setup`) and, on L1, Docker Desktop and the Docker images. On the day, the hotspot may be slow or have little data.

| Laptop | OS | Service | Port(s) | Operator |
|---|---|---|---|---|
| L1, infra | Windows + Docker Desktop | Consul, RabbitMQ, Traefik (Docker) | 80, 8080, 8500, 5672, 15672 | the presenter (recommended: Djamel Eddine's laptop, where this setup already passed the full test) |
| L2 | Windows | auth-service | 8001 | |
| L3 | Windows | directory-service + its replica | 8002, 8012 | |
| L4 | Windows | booking-service | 8003 | |
| L5 | Windows | notification-service (API + worker) | 8004 | |
| L6 | Windows | ui-service | 8000 | |

**Two secrets, written on one sheet of paper and shared by the group:**
- the **RabbitMQ password**: L1 sets it, and L4 and L5 type it;
- the **admin email and password**: L2 types them, and L1 uses them for the seed. Suggested email: `admin@sehatii.demo`.

Use letters and digits only.

**On the day:** every laptop joins **the same hotspot** (a phone or a router, not the university Wi-Fi), then follows its card. Start in this order: **L1, L2, L3, L4, L5, L6**. Wait for the previous laptop's "listening" line before starting the next.

---

## L1: infrastructure (Windows, Docker Desktop)

L1 is also the best laptop for the presenter: the site, Consul, Traefik and RabbitMQ are all open in its browser.

**The day before**

1. **Docker Desktop:** installed and showing "Engine running". If it's missing: `winget install -e --id Docker.DockerDesktop`, restart, start Docker Desktop, and accept the WSL installation it asks for. It's a large download; do it tonight.
2. **Python and Git:** `winget install -e --id Python.Python.3.13` and `winget install -e --id Git.Git`, then reopen PowerShell.
3. **The code, the images and the scripts' Python packages:**
   ```powershell
   git clone https://github.com/Bazoun-Abderraouf/sehatii-wams.git
   cd sehatii-wams
   docker compose -f infra\docker-compose.infra.yml pull
   py -3.13 -m venv .venv-scripts
   .\.venv-scripts\Scripts\python.exe -m pip install requests
   ```
4. **The firewall rule,** in PowerShell "Run as administrator":
   ```powershell
   New-NetFirewallRule -DisplayName "Sehatii infra" -Direction Inbound -Protocol TCP -LocalPort 80,8080,8500,5672,15672 -Action Allow
   ```

**On the day** (in the `sehatii-wams` folder, normal PowerShell)

1. Start Docker Desktop and wait for "Engine running".
2. Start the infrastructure:
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\infra\start-infra.ps1
   ```
   The first time, it asks for the RabbitMQ password and the admin email and password (from the paper). At the end, it prints **L1-ip** and the four addresses. Give L1-ip to everyone.
3. Open the four addresses in the browser: the site, Consul, Traefik, RabbitMQ (user `sehatii`).
4. When L2 to L6 are all green in Consul, seed and test:
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\run_checks.ps1 -InfraIp <L1-ip> -Seed
   ```
   The expected results are `SMOKE SUMMARY: 15 passed, 0 failed`, `ALL PASSING: yes` and `DISTINCT HOSTS: 5`. The outputs are saved in `docs\deployment-proof\`.
5. To test again later, for example live at the end of the demo, run the same command **without** `-Seed`.

**At the end:** `docker compose -f infra\docker-compose.infra.yml down`.

**If L1 is a Linux laptop instead** (Fedora with Docker Engine): the bash commands are in DEPLOYMENT.md, parts B1, B2 and B5.

---

## L2: auth-service (Windows)

**The day before** (normal PowerShell, then PowerShell as administrator for the firewall)

```powershell
git clone https://github.com/Bazoun-Abderraouf/sehatii-wams.git
cd sehatii-wams\services\auth_service
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```

As administrator:

```powershell
New-NetFirewallRule -DisplayName "Sehatii auth" -Direction Inbound -Protocol TCP -LocalPort 8001 -Action Allow
```

**On the day**

1. `ipconfig`, then take the IPv4 address of the Wi-Fi adapter. This is **my-ip**.
2. `powershell -ExecutionPolicy Bypass -File ..\..\scripts\netcheck.ps1 -InfraIp <L1-ip>`. Every line must say `OK`.
3. `powershell -ExecutionPolicy Bypass -File .\run.ps1 -InfraIp <L1-ip> -MyIp <my-ip>`.
4. On the first run it asks for the **admin email and password** (from the paper). Wait for `auth-service listening on 0.0.0.0:8001`.

**Keep the window open.** Closing it stops the service.

---

## L3: directory-service and its replica (Windows)

**The day before:** the same as L2, in `services\directory_service`. The firewall rule (as administrator):

```powershell
New-NetFirewallRule -DisplayName "Sehatii directory" -Direction Inbound -Protocol TCP -LocalPort 8002,8012 -Action Allow
```

**On the day**

1. `ipconfig` → **my-ip**; netcheck as on L2.
2. First window: `powershell -ExecutionPolicy Bypass -File .\run.ps1 -InfraIp <L1-ip> -MyIp <my-ip>`. Wait for `listening on 0.0.0.0:8002`.
3. Second window, in the same folder: `powershell -ExecutionPolicy Bypass -File .\run.ps1 -InfraIp <L1-ip> -MyIp <my-ip> -Port 8012`.

**During the demo:** you will be asked to press **Ctrl+C in the second window** (the replica stops), then to run the same command again.

---

## L4: booking-service (Windows)

**The day before:** the same as L2, in `services\booking_service`. The firewall rule: port **8003** (`-DisplayName "Sehatii booking"`).

**On the day:** `ipconfig` → **my-ip**; netcheck; then `powershell -ExecutionPolicy Bypass -File .\run.ps1 -InfraIp <L1-ip> -MyIp <my-ip>`. On the first run it asks for the **RabbitMQ password** (from the paper).

---

## L5: notification-service, API and worker (Windows)

**The day before:** the same as L2, in `services\notification_service`. The firewall rule: port **8004** (`-DisplayName "Sehatii notification"`).

**On the day:** `ipconfig` → **my-ip**; netcheck; then `powershell -ExecutionPolicy Bypass -File .\run.ps1 -InfraIp <L1-ip> -MyIp <my-ip>`. It asks for the **RabbitMQ password**. Wait for `worker ready: queue notifications.appointments ...`.

**During the demo:** you will be asked to press **Ctrl+C** (the API and the worker stop), then to run the same command again.

---

## L6: ui-service (Windows)

**The day before:** the same as L2, in `services\ui_service`. The firewall rule: port **8000** (`-DisplayName "Sehatii ui"`).

**On the day:** `ipconfig` → **my-ip**; netcheck; then `powershell -ExecutionPolicy Bypass -File .\run.ps1 -InfraIp <L1-ip> -MyIp <my-ip>`. It asks nothing. Wait for `listening on 0.0.0.0:8000`.

The site is `http://<L1-ip>/`, opened from any laptop or phone on the hotspot (it goes through Traefik on L1). Always use exactly that address, not another name: the CSRF protection checks it.

---

## If the network changes (rehearsal at home, demo at the university)

Nothing to edit: run the same commands with the new IPs. On L1, `docker compose -f infra\docker-compose.infra.yml down`, then `start-infra.ps1` again. Each service registers again with its new IP. The data (the doctors and patients) stays on each laptop, and the seed can be run again without harm.
