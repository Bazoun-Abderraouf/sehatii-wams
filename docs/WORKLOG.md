# Sehatii WAMS: work log

Format per entry: date and stage; what was built or changed; what was run in the development container (with results); what was run on the team's machines (outputs in `docs/runs/`); fixes with their cause; open issues; decisions.

---

## 12 December 2026, stage 0 (setup)

- Private repository `Bazoun-Abderraouf/sehatii-wams` created; work is committed to `main`.
- Git identity for every commit: `bazoun abderraouf <185634330+Bazoun-Abderraouf@users.noreply.github.com>` (Raouf's GitHub noreply address). No attribution lines.
- `djainecode` to be added as a collaborator (Settings, Collaborators).
- Still to do on Raouf's Fedora laptop: the machine report and the image pulls.

## 12 December 2026, stage 1 (design and code)

### Built

- Repository tree: `services/`, `libs/`, `infra/`, `scripts/`, `docs/`.
- `libs/sehatii_common`: `conf.py` (`.env` loader, SQLite options), `settings_base.py`, `consul.py` (register with HTTP check and Traefik tags, discover with a 5-second cache, pick), `keys.py` (load and fetch the public key), `jwt_auth.py` (`HasRole`, `IsAdmin`, `IsDoctor`, `IsPatient`, `account_id`), `events.py` (Pika publisher with confirms, queue declaration), `health.py`, `instance.py`, `testing.py` (test key pair and token factory).
- The five services, each with models, migrations, serializers, ViewSets, routers, permissions, management commands (`bootstrap`, `register_consul`, `fetch_public_key`; booking `publish_outbox`; notification `consume_events`), tests, `requirements.txt`, `.env.example`, `Dockerfile`, `setup.sh`, `setup.ps1`, `run.sh`, `run.ps1`.
- ui-service: 17 pages in French (search, doctor page with slots, booking confirmation, login, register, logout, patient appointments, doctor agenda, availability, profile, notifications, admin doctors with two-step creation and retry page, admin appointments, system status from Consul), `api_client.py` (Bearer, refresh once on 401, friendly 503 page), `role_required`, CSS.
- `infra/`: `docker-compose.yml` (everything, including `directory2` and `notification-worker`), `docker-compose.infra.yml`, `traefik/traefik.yml`, `.env.example`.
- `scripts/`: `gen_jwt_keys.py`, `seed_demo.py` (8 doctors, 3 patients; `--direct` for testing), `smoke_test.py` (S01 to S15; `--direct`), `check_deployment.py`, `netcheck.sh`, `netcheck.ps1`, `dev/stub_consul.py`.
- `docs/ARCHITECTURE.md`, `docs/DEPLOYMENT.md` (single machine and multi-server, with troubleshooting), `docs/diagrams/` (5 PNGs drawn by `draw_diagrams.py`), `README.md`, `docs/deployment-proof/README.md` (template), `docs/report/rapport.md` and `rapport.pdf` (v0.9).

### Versions checked (WD-19)

- pip, 12 Dec 2026: Django 6.1.4, djangorestframework 3.18.3, djangorestframework-simplejwt 5.5.1, PyJWT 2.15.1, cryptography 51.0.1, pika 1.5.1, requests 2.34.2, waitress 3.0.2, whitenoise 6.12.0. Pinned exactly in each `requirements.txt`.
- Docker Hub registry API: `hashicorp/consul:1.20`, `rabbitmq:4-management`, `traefik:v3.3`, `python:3.13-slim` all exist (HTTP 200). Pulled: Traefik 3.3.7, RabbitMQ 4.4.1.

### Ran in the development container (Linux, Docker Engine 29.9)

| What | Result |
|---|---|
| Django tests, auth | 21 passed |
| Django tests, directory | 21 passed |
| Django tests, booking | 18 passed |
| Django tests, notification | 12 passed |
| Django tests, ui | 24 passed |
| `py_compile` on every script | OK |
| PyYAML parse of `traefik.yml` and both compose files | OK |
| `bash -n` on every `run.sh`, `setup.sh`, `netcheck.sh` | OK |
| PowerShell 7.4 parser on every `.ps1`; ASCII and no BOM check | OK (a 7.x parse does not prove 5.1 behaviour; the scripts use 5.1 syntax only) |
| **Full Docker Compose stack** (`infra/docker-compose.yml`, Docker Engine 29.9): build, up, `seed_demo.py`, `smoke_test.py` | **SMOKE SUMMARY: 15 passed, 0 failed** (`docs/runs/stage-1_compose-smoke.txt`) |
| `check_deployment.py` on that stack | all passing; Traefik balances `directory:8002` and `directory2:8012` (`docs/runs/stage-1_compose-check.txt`) |
| Resilience: worker stopped, book, queue shows 1 ready message, worker started | the message is consumed, 2 notifications created |
| Resilience: RabbitMQ stopped, book | 201; event pending in the outbox; after RabbitMQ restart `publish_outbox` published it and the worker consumed it |
| Resilience: `directory2` stopped | 6 of 6 searches answered by `directory:8002` |
| Services started with `run.sh` (venvs, waitress) on localhost with the stub Consul and RabbitMQ in Docker, `smoke_test.py --direct` | 13 passed, 1 expected failure (S01: the UI needs Traefik to render pages, so it shows its friendly 503 page), S13 WARN (no load balancer) (`docs/runs/stage-1_direct-smoke.txt`) |
| UI click-through with Playwright (patient, doctor, admin) | no 5xx; 20 screenshots in `docs/report/img/` |

Note on the compose build there: the development container reaches PyPI only through a proxy, so for that test we re-tagged a local `python:3.13-slim` with the proxy's CA certificate and built with host networking (`/tmp/override.yml`, not committed). The committed Dockerfiles and compose files are unchanged and need no proxy on Raouf's machine.

### Not run in the development container (needs the team's machines)

- The stack on Raouf's Fedora (SELinux `,Z`, firewalld): stage 2.
- `run.ps1` / `setup.ps1` under Windows PowerShell 5.1 on a real Windows laptop: stage 3.
- Anything across real laptops on Wi-Fi: stages 3 and 4.

### Fixes during the stage

- `directory` settings failed to load because Simple JWT imports `django.contrib.auth` models: added `django.contrib.auth` to every resource service's `INSTALLED_APPS` (no users are stored there).
- A sequential second booking of the same slot returned 400 (the slot check excluded taken slots) while S07 expects 409: the check now covers the grid and the past only, and a taken slot is left to the unique constraint (WD-22).
- ui-service would have needed DRF only to fetch the public key: moved the key helpers to `sehatii_common/keys.py`.
- Cosmetic: Sunday-first week in the UI, quieter Pika logs, status badge alignment.

### Decisions (new)

- **WD-21** The directory replica shares the first instance's database, so it runs on the same machine (compose: shared volume; laptops: L3 runs 8002 and 8012 from one folder). L6 runs only the UI. Reason: two SQLite files would hold different doctors. Consequence: the multi-server proof shows `DISTINCT HOSTS: 5` (L2 to L6), not 6.
- **WD-22** `POST appointments/`: 400 if not on the grid or past; a taken slot is a 409 from the database constraint.
- **WD-23** On the laptops the RabbitMQ URL is built from `RABBITMQ_HOST` + `RABBITMQ_PASSWORD` (URL-encoded); compose passes `RABBITMQ_URL`.
- **WD-24** `run.sh` / `run.ps1` write `.env` once (secrets) and export the IP-based settings from their parameters at every run.
- **WD-25** Deactivating a doctor in the UI updates the directory profile and the auth account.

### Requirements 2.1 to 2.7 (evidence so far)

| # | Requirement | Evidence |
|---|---|---|
| 2.1 | Business REST API | directory and booking APIs; tests; smoke S02, S05 to S12 |
| 2.2 | Auth service, tokens, roles, permissions | auth-service; tests; smoke S03, S04, S14 |
| 2.3 | Classic web application | ui-service; 24 tests; screenshots `docs/report/img/ui-*.png` |
| 2.4 | RabbitMQ async flow | outbox + worker; smoke S09, S12; resilience runs above |
| 2.5 | Consul registry and discovery | self-registration; booking's client-side discovery; smoke S15; `/systeme/` |
| 2.6 | Traefik reverse proxy and load balancer | Consul Catalog routes; smoke S13 (two instances) |
| 2.7 | Multi-server deployment | to be proven in stage 4 |

### Open issues

- Raouf: add `djainecode` as collaborator; paste the stage 0 machine report.
- The report's screenshots come from the development container's run; they may be replaced by screenshots from Raouf's run in stage 2.

## 12 December 2026, stage 2, run 1 (Raouf, Fedora)

- Raouf ran the stage 2 commands. Images built and all 10 containers came up; `check_deployment.py`: ALL PASSING, Traefik balances both directory instances.
- `seed_demo.py` did not run: the command still had the literal placeholders `<FIRST_ADMIN_EMAIL>`, which bash rejects ("syntax error near unexpected token newline"). So the smoke test gave 7 passed, 8 failed (S05 to S12 need the seeded doctors); S01 to S04 and S13 to S15 passed.
- Fix: the instructions now load `infra/.env` into the shell (`set -a; . infra/.env; set +a`) and pass `"$FIRST_ADMIN_EMAIL"`; DEPLOYMENT.md updated. Raouf reruns the seed and the smoke test.

## 12 December 2026, stage 2, run 2 (Raouf, Fedora)

- Seed with the credentials loaded from `infra/.env`: 8 doctors, 3 patients created.
- **Smoke test on Raouf's Fedora: SMOKE SUMMARY: 15 passed, 0 failed** (`docs/runs/stage-2_smoke.txt`), including S08 (one 201, nine 409) and S13 (5 + 5 across the two directory instances). Same result as the development container's run.
- `check_deployment.py`: all passing (`docs/runs/stage-2_check.txt`).
- Green after one fix round, which was a documentation fix.
- Report updated to 1.0 with these results.
- Pending from Raouf: the manual async test (worker stop / start) confirmation; the other members' names for the cover.

## 13 December 2026, repository and stage 3 (Windows)

- The repository history was squashed into one commit for the submission (`1891dc8`); the earlier history is archived in a private backup.
- Report 1.0 submitted on 13 December, 12:00.
- **Windows solo test** (Djamel Eddine's PC: Windows PowerShell 5.1, Python 3.13, Docker Desktop): the infrastructure in Docker (`docker-compose.infra.yml`) and the five services started with their real `setup.ps1` and `run.ps1`, each in its own window, advertised on the PC's Wi-Fi IP, plus the directory replica on 8012. Seed: 8 doctors, 3 patients. **SMOKE SUMMARY: 15 passed, 0 failed**; `check_deployment.py`: ALL PASSING, `DISTINCT HOSTS: 1` (one PC, as expected). Output: `docs/runs/stage-3_windows-solo.txt`. This replaces the two-machine dry run: it exercises every Windows script and the container-to-host path that the laptops use; only the Wi-Fi between machines remains for the 14th.
- Service windows showed only expected warnings (the smoke test's 403 and 409 checks, a 404 on the admin's profile lookup for a new account). The browser's `/favicon.ico` 404 is silenced by an empty icon in `base.html`.
- Added `docs/LAPTOP_CARDS.en.md` / `.fr.md` (one page per laptop, with what to prepare the day before) and `docs/DEMO_SCRIPT.en.md` / `.fr.md` (a 12-minute live demo on the six laptops, with the resilience scenarios and fallbacks). README links them.

## 13 December 2026, evening: infrastructure laptop on Windows, slides, team guide

- The infrastructure laptop (L1) is a Windows laptop with Docker Desktop: five laptops of the group run Windows and one runs Arch Linux. Laptop cards, demo script, DEPLOYMENT.md and the proof README updated; the Fedora path stays documented as an alternative.
- Added `infra/start-infra.ps1` (first run asks for the shared secrets and writes `infra\.env`, then starts the infrastructure and prints this laptop's IP and the URLs) and `scripts/run_checks.ps1` (seed with `-Seed`, smoke test saved under `docs/deployment-proof/`, deployment check).
- Diagrams now come in French and English (`*_en.png`); the deployment diagram shows L1 on Windows.
- Slides for the 14th in French and English (`docs/presentation/`, pptx and pdf, generated by `build_slides.py`): 14 slides; slides 1 to 5 open the talk, the live demo follows, slides 6 to 11 are kept for the questions (about 14 minutes in total, described in the demo script).
- Added `docs/TEAM_GUIDE.en.md` / `.fr.md`: the project explained from scratch, the flows with file references, the course concepts mapped to the code, the limits, and 40 likely questions with short answers.
- The asynchronous sequence diagram (`seq_async.png`, `seq_async_en.png`) was laid out again: its actor names and two labels overlapped on slide 8. Slides rebuilt.
- L6 (ui-service) moved from Arch Linux to Windows: all six laptops now run Windows. Laptop cards, DEPLOYMENT.md, the proof README, the deployment diagram and slide 10 updated; the Linux scripts stay documented as an option.

## 14 December 2026: demo script rewritten

- `docs/DEMO_SCRIPT.fr.md` / `.en.md` rewritten as one complete run: preparation, what to say on slides 1 to 5, each demo step with where to click, what to show and what to say (RabbitMQ pages included), the conclusion, and the troubleshooting table. It covers both modes: six laptops, and one laptop with Docker Compose (fallback or rehearsal).
- The single-machine fallback was rehearsed on the presenter's laptop: 15 passed, 0 failed, all passing.
- A two-PC deployment was added for a day with only two machines: PC1 runs the infrastructure, auth-service and ui-service; PC2 runs directory-service and its replica, booking-service and notification-service. New `scripts/start-services.ps1` opens one titled window per service, in order, and waits until each one answers on `/health/`; it checks that the infrastructure is reachable and asks the RabbitMQ password once. Guide: `docs/TWO_PC_SETUP.fr.md` / `.en.md`; the demo script gains a mode C; a two-PC deployment diagram and a two-PC version of the slides (`presentation_2pc_*`).
