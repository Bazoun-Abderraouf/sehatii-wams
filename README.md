# Sehatii WAMS

A microservices version of a core subset of **Sehatii**, a medical appointment booking platform for Algeria, built for the WAMS course ("Web Avancé et Microservices", ING4 GL, UMBB, 2026): Django, Django REST Framework, Simple JWT, RabbitMQ (Pika), Consul and Traefik.

Patients find private doctors by specialty and wilaya and book an in-person consultation in a free slot. Doctors publish their weekly availability, see their agenda and can cancel. An administrator manages doctors. Everyone is notified when an appointment is booked or cancelled.

![Architecture](docs/diagrams/architecture.png)

## Services

| Service | Port | Route through Traefik | Role |
|---|---|---|---|
| auth-service | 8001 | `/api/auth` | accounts, roles (PATIENT, DOCTOR, ADMIN), JWT RS256 |
| directory-service | 8002 (+ replica 8012) | `/api/directory` | specialties, 58 wilayas, doctor profiles, weekly availability |
| booking-service | 8003 | `/api/booking` | free slots, appointments (no double booking), outbox of events |
| notification-service | 8004 | `/api/notifications` | RabbitMQ worker and the notifications API |
| ui-service | 8000 | `/` | the web application (Django templates, French) |
| Traefik | 80, 8080 | | reverse proxy and load balancer (Consul Catalog provider) |
| Consul | 8500, 8600 | | service registry, health checks, discovery |
| RabbitMQ | 5672, 15672 | | topic exchange `sehatii.events`, durable queue `notifications.appointments` |

Each service has its own SQLite database (database per service), registers itself in Consul with a `/health/` check, and is routed by Traefik from its Consul tags.

## Quick start (one machine, Docker)

```bash
git clone https://github.com/Bazoun-Abderraouf/sehatii-wams.git && cd sehatii-wams
cp infra/.env.example infra/.env     # set RABBITMQ_PASSWORD, FIRST_ADMIN_EMAIL, FIRST_ADMIN_PASSWORD, DJANGO_SECRET_KEY
cd infra && docker compose up -d --build && cd ..
sleep 30
python3 -m venv .venv-scripts && .venv-scripts/bin/pip install requests
.venv-scripts/bin/python scripts/seed_demo.py --gateway http://localhost --admin-email <admin> --admin-password <password>
.venv-scripts/bin/python scripts/smoke_test.py --gateway http://localhost --consul http://localhost:8500
```

Then open http://localhost (UI), http://localhost:8500 (Consul), http://localhost:8080 (Traefik), http://localhost:15672 (RabbitMQ, user `sehatii`).

Multi-server deployment (one service per laptop): [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). On a Windows infrastructure laptop, `infra\start-infra.ps1` starts Consul, RabbitMQ and Traefik, and `scripts\run_checks.ps1 -InfraIp <ip> -Seed` seeds the demo data and runs the smoke test and the deployment check.

## Demo accounts (created by `scripts/seed_demo.py`)

| Role | Email | Password |
|---|---|---|
| Admin | from `FIRST_ADMIN_EMAIL` | from `FIRST_ADMIN_PASSWORD` |
| Doctors | `dr.amine.benali@sehatii.demo`, `dr.sara.khelifi@sehatii.demo`, `dr.karim.haddad@sehatii.demo` (20-minute slots), `dr.nadia.amrani@`, `dr.yacine.mebarki@`, `dr.lina.bouzid@`, `dr.rachid.saidi@`, `dr.meriem.ait-ali@sehatii.demo` | `Docteur2026` |
| Patients | `patient1@sehatii.demo` to `patient3@sehatii.demo` | `Patient2026` |

Demo-only credentials, for a local network.

## Tests

```bash
python3 -m venv .venv && .venv/bin/pip install -r services/booking_service/requirements.txt whitenoise==6.12.0
for s in auth directory booking notification ui; do (cd services/${s}_service && ../../.venv/bin/python manage.py test); done
```

96 Django tests (auth 21, directory 21, booking 18, notification 12, ui 24), plus `scripts/smoke_test.py` (15 end-to-end checks through Traefik).

## Repository map

```
docs/         WORKLOG, ARCHITECTURE, DEPLOYMENT, LAPTOP_CARDS, TWO_PC_SETUP, DEMO_SCRIPT, TEAM_GUIDE, diagrams/ (FR and *_en.png),
              report/, presentation/ (slides FR/EN, build_slides.py), runs/, deployment-proof/
libs/         sehatii_common: Consul, JWT/keys, RabbitMQ helpers, health, instance header, shared settings
services/     auth_service, directory_service, booking_service, notification_service, ui_service
              (each: manage.py, requirements.txt, .env.example, Dockerfile, setup.sh/.ps1, run.sh/.ps1, project, app, tests)
infra/        docker-compose.yml (everything, one machine), docker-compose.infra.yml (infra laptop), start-infra.ps1, traefik/traefik.yml
scripts/      gen_jwt_keys.py, seed_demo.py, smoke_test.py, check_deployment.py, run_checks.ps1, start-services.ps1, netcheck.sh/.ps1, dev/stub_consul.py
```

## Documentation

- [Architecture and design decisions](docs/ARCHITECTURE.md)
- [Deployment guide](docs/DEPLOYMENT.md)
- Laptop cards, one page per machine: [English](docs/LAPTOP_CARDS.en.md), [français](docs/LAPTOP_CARDS.fr.md)
- Deployment on two PCs (PC1: infrastructure, auth, ui; PC2: directory, booking, notification): [English](docs/TWO_PC_SETUP.en.md), [français](docs/TWO_PC_SETUP.fr.md)
- Live demo script: [English](docs/DEMO_SCRIPT.en.md), [français](docs/DEMO_SCRIPT.fr.md)
- Team guide (the whole project explained, likely questions): [English](docs/TEAM_GUIDE.en.md), [français](docs/TEAM_GUIDE.fr.md)
- Slides: français [pptx](docs/presentation/presentation_fr.pptx) / [pdf](docs/presentation/presentation_fr.pdf), English [pptx](docs/presentation/presentation_en.pptx) / [pdf](docs/presentation/presentation_en.pdf); two-PC version: français [pptx](docs/presentation/presentation_2pc_fr.pptx) / [pdf](docs/presentation/presentation_2pc_fr.pdf), English [pptx](docs/presentation/presentation_2pc_en.pptx) / [pdf](docs/presentation/presentation_2pc_en.pdf)
- Diagrams: French `docs/diagrams/*.png`, English `docs/diagrams/*_en.png`
- [Work log](docs/WORKLOG.md)
- Technical report (French): [docs/report/rapport.pdf](docs/report/rapport.pdf)

## Team

Group ING4 GL, UMBB, 2026: Bazoun Abderraouf, Aissaoui Djamel Eddine, Bouchiouani Abderrahmane, Boudhane Zakaria, Kendel Yasser, Richi Amine.
