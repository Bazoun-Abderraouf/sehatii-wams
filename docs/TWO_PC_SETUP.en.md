# Deployment on two PCs

*Version française : [TWO_PC_SETUP.fr.md](TWO_PC_SETUP.fr.md).*

This guide runs Sehatii on **two Windows PCs** instead of six laptops. The code is the same; only where the services run changes. The demo run is in [DEMO_SCRIPT.en.md](DEMO_SCRIPT.en.md) (mode C); the slides for this version are `docs/presentation/presentation_2pc_en.pptx` (and `.pdf`; French: `presentation_2pc_fr`).

## The split

| PC | What runs | Ports |
|---|---|---|
| **PC1** (the presenter's laptop) | Consul, RabbitMQ, Traefik (Docker Desktop); **auth-service**; **ui-service** | 80, 8080, 8500, 5672, 15672; 8001; 8000 |
| **PC2** | **directory-service** and its replica; **booking-service**; **notification-service** and its worker | 8002 and 8012; 8003; 8004 |

Why this split: every booking crosses the network. The interface (PC1) goes through Traefik (PC1) to booking (PC2); booking reads the doctor from directory (PC2), found through Consul (PC1); booking publishes to RabbitMQ (PC1); the worker (PC2) consumes from RabbitMQ (PC1). The two breakdowns of the demo (the worker, the replica) happen on PC2, while PC1 keeps serving the site.

What to say honestly if the jury asks: "The brief asks for one service per server; today we have two machines, so the services are spread over two hosts. The code doesn't change: each service starts on its own with `run.ps1`, and the `LAPTOP_CARDS` guide describes the one-service-per-laptop deployment."

## The paper (the secrets)

The same three values as usual: the **RabbitMQ password**, the administrator's **email** and **password**. They're already in `infra\.env` on PC1 (written by `start-infra.ps1` on its first run).

- **PC1** asks nothing: the launcher reads `infra\.env`.
- **PC2** asks for the RabbitMQ password **once** (on the first run). Letters and digits only.

## The day before (or at least an hour before)

### PC1

Normally already done (the `wams\clean` folder, Docker Desktop, the environments of all services). To check:

1. The repository is up to date:
   ```powershell
   cd "C:\Users\djamel\Documents\New fool\wams\clean"
   git pull
   ```
2. The auth and ui environments exist (`services\auth_service\.venv` and `services\ui_service\.venv`). Otherwise:
   ```powershell
   foreach ($s in "auth","ui") { powershell -ExecutionPolicy Bypass -File ".\services\${s}_service\setup.ps1" }
   ```
3. The two firewall rules, in PowerShell "Run as administrator":
   ```powershell
   New-NetFirewallRule -DisplayName "Sehatii infra" -Direction Inbound -Protocol TCP -LocalPort 80,8080,8500,5672,15672 -Action Allow
   New-NetFirewallRule -DisplayName "Sehatii services" -Direction Inbound -Protocol TCP -LocalPort 8000,8001 -Action Allow
   ```
   (If "Sehatii infra" already exists, run only the second line.)

### PC2

1. **Python 3.13 and Git** (if missing), then reopen PowerShell:
   ```powershell
   winget install -e --id Python.Python.3.13
   winget install -e --id Git.Git
   ```
2. **The code** (in any folder, for example Documents):
   ```powershell
   cd $env:USERPROFILE\Documents
   git clone https://github.com/Bazoun-Abderraouf/sehatii-wams.git
   cd sehatii-wams
   ```
3. **The environments of the three services** (a few minutes, needs Internet):
   ```powershell
   foreach ($s in "directory","booking","notification") {
       Write-Host "=== setup $s ===" -ForegroundColor Cyan
       powershell -ExecutionPolicy Bypass -File ".\services\${s}_service\setup.ps1"
   }
   ```
4. **The firewall rule**, in PowerShell "Run as administrator":
   ```powershell
   New-NetFirewallRule -DisplayName "Sehatii services" -Direction Inbound -Protocol TCP -LocalPort 8002,8003,8004,8012 -Action Allow
   ```

## On the day, in order

### 1. The network

Both PCs join **the same access point**: a phone hotspot, or a router. Not the university Wi-Fi, which often isolates devices from each other. If Windows asks "Allow your PC to be discoverable", answer yes (Private profile).

### 2. PC1: the infrastructure

Docker Desktop running and showing "Engine running". Then, in the repository folder:

```powershell
cd "C:\Users\djamel\Documents\New fool\wams\clean"
docker compose -f infra\docker-compose.yml down
powershell -ExecutionPolicy Bypass -File .\infra\start-infra.ps1
```

The first line stops the single-machine version if it's still running (otherwise its containers would mix with the deployment; nothing to fear, the data stays). `start-infra.ps1` asks nothing and prints **PC1's IP** at the end ("L1-ip"). Write it down and give it to PC2.

### 3. PC1: auth and the interface

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start-services.ps1 -InfraIp <PC1-ip> -Services auth,ui
```

The launcher checks that the infrastructure answers, opens **one window per service** (titled "Sehatii auth :8001" and "Sehatii ui :8000"), and waits until each one answers. Expected: `auth is up …`, `ui is up …`, then `All started.`

### 4. PC2: the business services

In the repository folder on PC2:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start-services.ps1 -InfraIp <PC1-ip> -Services directory,directory2,booking,notification
```

On the first run, it asks for **the RabbitMQ password** (from the paper), once. Then it opens four windows, in order: "Sehatii directory :8002", "Sehatii directory2 :8012", "Sehatii booking :8003", "Sehatii notification :8004". Expected: four `… is up …` lines, then `All started.`

**Nobody closes these windows:** closing a window stops its service.

### 5. PC1: the data and the check

In Consul (`http://<PC1-ip>:8500/ui/dc1/services`): six services, all green; `directory` has 2 instances. Then:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_checks.ps1 -InfraIp <PC1-ip> -Seed
```

Expected:

- `SEED DONE: 8 doctors, 3 patients.` (on the first run on these databases; afterwards "exists" instead of "created", which is normal);
- `SMOKE SUMMARY: 15 passed, 0 failed`;
- `ALL PASSING: yes`;
- **`DISTINCT HOSTS: 2`**, and in the ADDRESS column: auth and ui with PC1's IP, directory (twice), booking and notification with PC2's IP.

The outputs are saved in `docs\deployment-proof\`.

### 6. The proof (before the jury arrives)

- Screenshots: Consul's Services page (all green), the `directory` page (2 instances, PC2's IP), Traefik HTTP Routers and the `directory@consulcatalog` service (2 servers), RabbitMQ (the `notifications.appointments` queue, 1 consumer).
- On each PC: `ipconfig` and the service windows (screenshot or photo).
- A photo of the two PCs side by side.

### 7. The rehearsal

Once through the full [DEMO_SCRIPT.en.md](DEMO_SCRIPT.en.md), in mode C. Then, during the real demo, pick other appointment times than in the rehearsal.

## During the demo: what changes in mode C

| Step | Who | What |
|---|---|---|
| 2 (Consul) | Presenter | "The services are spread over two machines": show PC2's IP in `directory`, and PC1's in `auth` |
| 9 (worker stopped) | PC2's operator | **Ctrl+C in the "Sehatii notification :8004" window** (the worker stops with it). To restart: in the repository folder on PC2, `powershell -ExecutionPolicy Bypass -File .\scripts\start-services.ps1 -InfraIp <PC1-ip> -Services notification` |
| 10 (replica stopped) | PC2's operator | **Ctrl+C in the "Sehatii directory2 :8012" window**. To restart: the same command with `-Services directory2` |
| 12 (check) | Presenter | `run_checks.ps1 -InfraIp <PC1-ip>` (no `-Seed`): `15 passed`, `DISTINCT HOSTS: 2`: "two distinct machines" |

## If something goes wrong

| What you see | What to do |
|---|---|
| PC2's launcher says `Cannot reach <PC1-ip> on port(s) …` | The two PCs aren't on the same access point, or the infrastructure isn't started on PC1, or the "Sehatii infra" rule is missing on PC1 |
| `No .venv for …` | Run that service's `setup.ps1` (section "The day before") |
| `… did not answer within 3 minutes` | Read the red lines in that service's window; fix, then run the same launcher again (services already running are skipped) |
| `ACCESS_REFUSED` in the booking or notification window | Wrong RabbitMQ password: close that window, rename that service's `.env` to `.env.old`, run the launcher again with that service |
| A PC2 service stays red in Consul | The "Sehatii services" rule is missing on PC2, or the IP changed: run the launcher again (it detects the IP again) |
| Every API answers 401 | A service started before auth: restart it (Ctrl+C in its window, then the launcher with that service) |
| A form gives 403 | Open the site with exactly `http://<PC1-ip>/` |
| The network is lost | Mode B on PC1: `docker compose -f infra\docker-compose.infra.yml down`, then `docker compose -f infra\docker-compose.yml up -d` (see the demo run) |

## Afterwards

- PC2: Ctrl+C in each service window.
- PC1: Ctrl+C in the auth and ui windows, then `docker compose -f infra\docker-compose.infra.yml down`.
