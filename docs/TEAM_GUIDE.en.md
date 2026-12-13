# Sehatii WAMS: the team guide

*Version française : [TEAM_GUIDE.fr.md](TEAM_GUIDE.fr.md).*

This guide explains the whole project from scratch, so that anyone in the group can present it and answer the jury's questions. Read it once from top to bottom, then keep section 9 (the questions) open on the day.

---

## 1. The project in one minute

Sehatii is a medical appointment booking platform for Algeria. A patient searches for a private doctor by specialty and wilaya, sees the doctor's free time slots, and books one. The doctor publishes a weekly availability and sees an agenda. An administrator manages the doctors. Everyone receives notifications when an appointment is booked or cancelled.

We built it as **five Django microservices**:

| Service | Owns | Port |
|---|---|---|
| auth-service | accounts and roles; issues the JWTs | 8001 |
| directory-service | specialties, wilayas, doctors, weekly availability | 8002 (and a replica on 8012) |
| booking-service | slots and appointments | 8003 |
| notification-service | notifications (an API and a RabbitMQ worker) | 8004 |
| ui-service | the web interface, in Django templates | 8000 |

**Around them sits the infrastructure:**
- **Traefik** is the single entry point (reverse proxy and load balancer), on port 80.
- **Consul** is the service registry, with health checks, on port 8500.
- **RabbitMQ** is the message broker, on port 5672, with its UI on 15672.

**Deployment:** each microservice runs on its own laptop. The infrastructure runs in Docker on a sixth laptop.

The project's two strongest points:
1. **Double booking is impossible, and the database guarantees it.**
2. **The asynchronous flow survives failures:** a stopped worker, a stopped broker, a stopped instance.

---

## 2. The five services, one by one

Every service has the same structure (`services/<name>_service/`):
- `manage.py`, a Django project folder (settings, urls, wsgi) and one app;
- `requirements.txt`, `.env.example`, a `Dockerfile`;
- `setup.ps1` / `setup.sh` (creates the virtual environment), `run.ps1` / `run.sh` (starts the service);
- tests in `<app>/tests.py`.

The shared code lives in `libs/sehatii_common/`: Consul, JWT, RabbitMQ, health check, shared settings.

### 2.1 auth-service (`services/auth_service`, app `accounts`)

**What it does:** registration (patients only), login (JWT), "who am I", account management for the admin, and the public key.

**How:**
- **The custom user model** is `Account` (`accounts/models.py`): `AbstractBaseUser` + `PermissionsMixin`, `USERNAME_FIELD = "email"`, a `role` field (PATIENT, DOCTOR or ADMIN), and a manager with `create_user` / `create_superuser`. Saving an account puts it in exactly one Django group, the one matching its role.
- **Groups and permissions** are created by a `post_migrate` handler (`accounts/signals.py`). ADMIN has add, change, delete and view on accounts; DOCTOR and PATIENT have view. The same handler creates the first admin from `FIRST_ADMIN_EMAIL` and `FIRST_ADMIN_PASSWORD`, once.
- **JWT with Simple JWT**, signed **RS256** (`auth_service/settings.py`): access 30 minutes, refresh 1 day. The custom serializer (`SehatiiTokenObtainPairSerializer`) adds the claims `role`, `email` and `full_name`.
- **Endpoints** (under `/api/auth/`):

  | Endpoint | What it does |
  |---|---|
  | `register/` | creates a patient |
  | `token/` | login |
  | `token/refresh/` | a new access token from the refresh token |
  | `me/` | the logged-in account |
  | `public-key/` | the RS256 public key |
  | `accounts/` | a ViewSet with a router, ADMIN only |

  The `accounts/` ViewSet is protected twice: `IsAdminRole` (the role claim) and `DjangoModelPermissions` (the group's permissions). DELETE answers 405 on purpose: accounts are deactivated, never deleted.

### 2.2 directory-service (`services/directory_service`, app `directory`)

**What it does:** reference data (12 specialties, the 58 wilayas, loaded by the data migration `0002_reference_data.py` from `directory/reference_data.py`), doctor profiles, and their weekly availability.

**How:**
- **Models:**
  - `Specialty`;
  - `Wilaya`;
  - `DoctorProfile`: `account_id` is the auth account's id. It's a plain number, **not a foreign key**, because the account lives in another service.
  - `WeeklyAvailability`: weekday, start and end time.
- **The serializer validates availability windows:** start before end, length a multiple of the slot size, no overlap.
- **`DoctorViewSet`:**
  - the public search (`?specialty=`, `?wilaya=`, `?q=` on the name; paginated, active doctors only);
  - detail with the availabilities;
  - admin create and update;
  - `@action` `me` (a doctor's own profile) and `by-account/<id>`;
  - `get_permissions()` gives different rules per action: anyone can read, only an admin can create.
- **`AvailabilityViewSet`:** a doctor manages only their own windows (`get_queryset` filters on the doctor's profile).
- **Authentication:** it verifies tokens locally with the public key (`JWTStatelessUserAuthentication`). It never calls auth to check a token.

### 2.3 booking-service (`services/booking_service`, app `booking`)

**What it does:** free slots, booking, the list of appointments per role, and cancellation.

**How:**
- **Models (`booking/models.py`):**
  - `Appointment`: patient id and name; doctor id, account id and name, specialty and wilaya. Those are copied at booking time, a **snapshot** of data that belongs to directory. It also holds start, end, status and the cancellation reason.
  - **The constraint** `one_booked_appointment_per_slot`: a **partial unique constraint** on (doctor, start) where the status is BOOKED. Two active appointments on the same slot are impossible, whatever the code does.
  - `OutboxEvent`: events waiting to be published.
- **Free slots** (`booking/slots.py`):
  1. booking asks directory for the doctor's profile and windows (`booking/directory_client.py`). It finds directory **through Consul** (client-side discovery), and falls back to the gateway if Consul doesn't answer;
  2. it cuts the windows into slots in Algiers time;
  3. it removes past slots and already booked ones.
- **Booking** (`AppointmentViewSet.create` in `booking/views.py`):
  1. check the slot is on the doctor's grid and in the future (otherwise 400);
  2. in **one transaction**, write the appointment **and** the outbox event;
  3. if the database constraint fires, answer **409 SLOT_TAKEN**;
  4. after the commit, publish the pending events to RabbitMQ.
- **Lists per role** (`get_queryset`): a patient sees their own appointments, a doctor sees theirs, an admin sees all. Another user's appointment is simply not in the queryset, so it's a **404**.
- **Cancellation** (`@action cancel`): only from BOOKED (otherwise 409). A doctor or an admin must give a reason. A patient can't cancel a past appointment. It publishes `appointment.cancelled`.
- **SQLite settings** (`libs/sehatii_common/conf.py`): a 20-second timeout, `IMMEDIATE` transactions and WAL. Concurrent writers wait instead of failing, and the losers of a race get the clean 409.

### 2.4 notification-service (`services/notification_service`, app `notifications`)

**What it does:** turns appointment events into notifications for the patient and the doctor, and serves them to the UI.

**How:**
- **The worker** is a management command, `python manage.py consume_events` (`notifications/management/commands/consume_events.py`):
  - `BlockingConnection`;
  - declares the topic exchange `sehatii.events` and the durable queue `notifications.appointments`, bound with `appointment.*`;
  - `basic_qos(prefetch_count=1)` and `auto_ack=False`.
- **For each message,** it calls `handle_event` (`notifications/handlers.py`), which writes two notifications in French, then sends **`basic_ack`**:
  - a malformed message is dropped (`nack`, no requeue);
  - a database error puts it back in the queue (`nack`, requeue).
  - If RabbitMQ is unreachable, the worker retries every 5 seconds.
- **Idempotence:** each notification is unique on (event_id, recipient) and created with `get_or_create`, so a message delivered twice creates nothing new.
- **API** (`/api/notifications/`): the user's own list, the unread count, mark one as read, mark all as read.
- **In `run.ps1` / `run.sh`,** the worker starts next to the API and stops with it.

### 2.5 ui-service (`services/ui_service`, app `portal`)

**What it does:** the classic web application, in French: search, doctor page and slots, register, login, the patient's appointments, the doctor's agenda and availability, notifications, the admin's doctors and appointments, and the system page.

**How:**
- **Django views and templates** (`base.html` with blocks and `{% extends %}`), Django forms with `{% csrf_token %}`.
- **It owns no business data.** Every piece of data comes from the APIs, called **server-side** through Traefik (`portal/api_client.py`, with `requests` and a 5-second timeout).
- **After login,** the access and refresh tokens are kept in the **Django session**; the browser only has an HttpOnly session cookie. `api_client` adds `Authorization: Bearer`; on a 401 it refreshes once, and if that fails, it logs the user out ("Session expirée").
- **The `role_required` decorator** protects pages by role. That's only for display: security is enforced by the APIs.
- **If an API is down,** the user gets a friendly page ("Service momentanément indisponible"), not a crash.
- **The system page** (`/systeme/`, admin) reads Consul live: services, instances, health.

---

## 3. The flows, step by step

### 3.1 Login

1. The user submits the login form to ui-service (POST with the CSRF token).
2. The UI calls `POST /api/auth/token/` through Traefik.
3. auth checks the password and signs an access token and a refresh token with its **private** key. The access token carries `user_id`, `role`, `email` and `full_name`.
4. The UI keeps the tokens in the session and redirects.
5. From then on, every API call carries `Authorization: Bearer <access>`. Each service checks the signature and the expiry **locally**, with the public key, which it fetched from auth at startup through Consul.

### 3.2 Search

The browser goes to `http://<L1>/`. Traefik routes `/` to ui-service, and the UI calls `/api/directory/doctors/?specialty=...`. Traefik balances that between the two directory instances; the `X-Sehatii-Instance` response header shows which one answered.

### 3.3 Booking (synchronous part)

1. The patient confirms a slot. The UI calls `POST /api/booking/appointments/` with `{doctor_id, start_at}`.
2. booking asks Consul for a healthy directory instance, and gets the doctor and their windows.
3. booking checks the slot is on the grid and in the future.
4. One transaction writes the appointment and the outbox event. If the slot is taken, the unique constraint fails, and the answer is 409.
5. The answer is 201, and the UI shows "Rendez-vous confirmé".

### 3.4 Notification (asynchronous part)

1. After the commit, booking publishes the pending events. Each one is a persistent message (`delivery_mode=2`) with publisher confirms, sent to the topic exchange with the routing key `appointment.booked`. The event is then marked as published.
2. The exchange routes the message to the durable queue (binding `appointment.*`).
3. The worker receives it (prefetch 1), creates the two notifications idempotently, and acknowledges.
4. The UI's badge shows the unread count.

### 3.5 What happens when something breaks

| What stops | What happens |
|---|---|
| **The notification worker** | Booking still works: booking doesn't call notification. Messages wait in the queue ("Ready" in the RabbitMQ UI) and are consumed when the worker comes back |
| **RabbitMQ** | Booking still works: the event stays in the outbox table. It's published at the next booking, or by `manage.py publish_outbox` |
| **One directory instance** | Consul's health check marks it critical; Traefik and booking only use healthy instances; search keeps working |
| **auth** | People already logged in keep working until their access token expires: verification is local. New logins fail |

---

## 4. The course concepts, and where they are in our code

| Concept | Where |
|---|---|
| Models, migrations, data migration | every app's `models.py`, `migrations/`; the reference data in `directory/migrations/0002_reference_data.py` (`RunPython`) |
| `ModelSerializer`, `validate_<field>`, `validate` | `directory/serializers.py` (availability windows), `accounts/serializers.py` (email, password) |
| `ModelViewSet` + `DefaultRouter`, `@action` | `directory/views.py` (`me`, `by-account`), `booking/views.py` (`cancel`), each `urls.py` |
| `get_queryset()` per user | booking (own appointments), directory (own availability), notification (own notifications) |
| `get_permissions()` per action, custom `BasePermission` | `directory/views.py`; `libs/sehatii_common/jwt_auth.py` (`HasRole`, `IsPatient`, `IsDoctor`, `IsAdmin`) |
| Pagination | `PageNumberPagination`, page size 10 (`settings_base.py`) |
| Custom user model, manager | `accounts/models.py` (`AUTH_USER_MODEL = "accounts.Account"`) |
| Groups and permissions in `post_migrate` | `accounts/signals.py`, `accounts/apps.py` |
| Simple JWT (`TokenObtainPairView`, `TokenRefreshView`, custom claims) | `accounts/views.py`, `accounts/serializers.py` |
| 401 vs 403 | 401: no token or a bad token; 403: the wrong role. Smoke test S04 |
| Templates, `{% extends %}`, blocks, forms, CSRF | `ui_service/portal/templates/portal/`, `portal/forms.py` |
| Pika: `BlockingConnection`, exchange, durable queue, `delivery_mode=2`, `basic_qos`, manual `basic_ack` | `libs/sehatii_common/events.py`, `consume_events.py` |
| Consul: register with a health check, discover healthy instances | `libs/sehatii_common/consul.py` (`register`, `discover`, `pick`) |
| Traefik: reverse proxy, Consul Catalog provider, routers, `PathPrefix`, load balancing | `infra/traefik/traefik.yml`, the tags in `consul.py` (`traefik_tags`) |
| Database per service | one SQLite file per service, on its own machine |
| Client-side vs server-side discovery | booking → directory (client side); browser and UI → Traefik (server side) |

---

## 5. The infrastructure

- **Consul** (`hashicorp/consul:1.20`, server mode, `-bootstrap-expect=1`, UI on 8500):
  - **Registration:** each service registers itself at startup (`manage.py register_consul`) with `PUT /v1/agent/service/register`. The registration has an ID, a name, the machine's IP and port, the Traefik tags, and an HTTP check on `/health/` every 10 seconds. A service that stays critical for one minute is deregistered.
  - **Discovery:** `GET /v1/health/service/<name>?passing=true` returns only the healthy instances.
- **Traefik** (`traefik:v3.3`):
  - **Configuration:** the static configuration is in `infra/traefik/traefik.yml`, with entrypoint `web` on :80, the dashboard on :8080, and provider `consulCatalog` with `exposedByDefault: false`.
  - **Routes:** each service's Consul tags create its route (`PathPrefix(/api/auth)` and so on; the UI is `/` with the lowest priority). Both directory instances share one Traefik service, so Traefik load-balances them round robin.
- **RabbitMQ** (`rabbitmq:4-management`):
  - **The user:** a dedicated user `sehatii`. The default `guest` user can only connect from localhost, and the services connect from other laptops.
  - **Routing:** exchange `sehatii.events` (topic, durable), queue `notifications.appointments` (durable), binding `appointment.*`.

**What happens when a service starts** (`run.ps1` / `run.sh`, the same steps everywhere):
1. `migrate`;
2. `bootstrap` (the service's initial data);
3. `fetch_public_key` (every service except auth): it finds auth through Consul and saves its public key;
4. `register_consul` with this laptop's IP;
5. `waitress-serve` on 0.0.0.0 and the service's port.

---

## 6. Running it

- **One machine (Docker Compose):** `docker compose -f infra/docker-compose.yml up -d --build` starts everything, including the second directory instance and the worker (DEPLOYMENT.md, part A).
- **Multi-server:** [LAPTOP_CARDS.en.md](LAPTOP_CARDS.en.md):
  1. L1 runs `infra/start-infra.ps1`;
  2. L2 to L6 run `setup` then `run` with `-InfraIp` and `-MyIp`;
  3. L1 runs `scripts/run_checks.ps1 -Seed`.
- **Demo data** (`scripts/seed_demo.py`): 8 doctors (password `Docteur2026`), 3 patients (`Patient2026`), created through the APIs.
- **Proof** (`scripts/check_deployment.py`): what Consul and Traefik see, with each instance's IP, and the count of distinct hosts.
- **Reset a laptop:** stop the service, delete `db.sqlite3*`, `.env` and (auth only) `keys\` in its folder, and run again.

---

## 7. Tests

- **96 Django tests:** auth 21, directory 21, booking 18, notification 12, ui 24. Run them with `python manage.py test` in each service. External calls (Consul, directory, RabbitMQ) are mocked.
- **`scripts/smoke_test.py`:** 15 end-to-end checks through Traefik. 15 of 15 passed in Docker on Fedora, and with the real Windows scripts on Windows.

  | Check | What it covers |
  |---|---|
  | S01–S02 | the site and the reference data |
  | S03 | register and login |
  | S04 | 401 and 403 |
  | S05–S06 | search and slots |
  | S07 | booking, then 409 on the same slot |
  | S08 | 10 parallel bookings: 1 × 201, 9 × 409 |
  | S09 | the notification through RabbitMQ |
  | S10–S11 | the doctor sees it; another patient gets 404 |
  | S12 | cancellation and its notification |
  | S13 | load balancing |
  | S14 | refresh |
  | S15 | Consul, everything passing |

- **Resilience,** checked by hand: the worker stopped, RabbitMQ stopped, the replica stopped (section 3.5).

---

## 8. Limits (say them before the jury does)

| Limit | What production would use instead |
|---|---|
| HTTP on the local network | HTTPS through Traefik (Let's Encrypt) |
| One Consul server, no ACLs | 3 or 5 servers, with ACLs |
| SQLite per service | PostgreSQL per service |
| The two directory instances share one SQLite file, so they run on the same laptop | a shared database server would let replicas run anywhere |
| No refresh-token revocation; `ALLOWED_HOSTS = ["*"]` on a private network | revocation, and strict host lists |
| Creating a doctor takes two calls (auth, then directory); if the second fails, the admin page offers to retry | a saga |
| No email or SMS, only in-app notifications | real email and SMS sending |

---

## 9. Likely questions, with short answers

**Architecture**
1. *Why microservices here?* Each business capability (accounts, directory, booking, notifications, UI) is independent: its own code, its own database, its own deployment. We can scale or restart one without touching the others, which the demo shows.
2. *Why these five boundaries?* They follow the business: who you are (auth), who the doctors are (directory), when they're free and what's booked (booking), who must be told (notification), and the presentation (ui).
3. *What does "database per service" mean in your project?* Each service has its own SQLite file on its own machine, with no shared tables and no foreign keys across services. Booking keeps a snapshot of the doctor's name instead of joining the directory database.
4. *How do services communicate?* Synchronously in REST over HTTP (through Traefik, or directly after Consul discovery), and asynchronously through RabbitMQ events.
5. *What's the role of the API gateway?* Traefik is the single entry point: it routes by path to the right service, balances the load and hides the internal addresses.
6. *Is your system stateless?* The APIs are: every request carries its JWT and needs no server memory of earlier requests. The UI keeps a Django session for the browser, and the data is in each service's database.
7. *What's the difference from a monolith?* One deployable unit and one database versus independent services. We gain independence and resilience; we pay with network calls, more operations and harder transactions across services.

**Security**
8. *How does authentication work?* auth checks the password and issues an RS256-signed JWT. The other services verify it locally with auth's public key.
9. *Why RS256 instead of a shared secret?* Only auth can sign, because only it holds the private key. The others can only verify, so a compromised service can't forge tokens.
10. *Where are roles checked?* In each API: a custom permission class reads the `role` claim. auth also uses Django groups and model permissions. The UI hides links, but that's only for display.
11. *401 or 403?* 401 means no valid token (not authenticated). 403 means a valid token with the wrong role (not allowed).
12. *Can a patient see another patient's appointment?* No. It isn't in their queryset, so they get 404, which doesn't even reveal that it exists.
13. *How is the UI protected?* Django forms with the CSRF token, the tokens kept server-side in the session, and an HttpOnly cookie.
14. *What happens when the access token expires?* The UI uses the refresh token once to get a new one. If that fails, the session ends.
15. *What if auth goes down?* Logged-in users keep working until their token expires, because verification is local. New logins fail.

**Booking and data**
16. *How do you prevent double booking?* With a partial unique constraint in booking's database: one BOOKED appointment per (doctor, start). The database rejects the second insert, and we answer 409.
17. *Why in the database and not in code?* Checking in code first leaves a race between the check and the insert. Only the database sees both writes atomically. Our test sends 10 simultaneous bookings: exactly one succeeds.
18. *How are slots computed?* From the doctor's weekly windows (from directory), cut into slots of the doctor's length, in Algiers time, minus past slots and booked ones.
19. *Why copy the doctor's name into the appointment?* Database per service: booking can't join directory's tables. The snapshot keeps the appointment readable even if directory is down.

**Asynchronous communication**
20. *What is asynchronous in your project?* The notifications. booking publishes `appointment.booked` or `appointment.cancelled` without waiting for anyone, and the worker processes them when it can.
21. *Why RabbitMQ and not a direct HTTP call?* Loose coupling: booking doesn't know or wait for notification. If notification is down, the messages wait in the queue.
22. *What is the exchange type, and why?* Topic, with routing keys `appointment.booked` and `appointment.cancelled` and a binding `appointment.*`. Another service could later subscribe to only some events.
23. *How do messages survive a broker restart?* Durable exchange, durable queue, persistent messages (`delivery_mode=2`), and publisher confirms.
24. *Why manual acknowledgement?* The message is removed only after the notifications are saved. If the worker crashes in between, RabbitMQ redelivers it.
25. *And if a message is delivered twice?* The consumer is idempotent: notifications are unique on (event_id, recipient), so the second delivery creates nothing.
26. *What is the outbox?* The event is written in the same transaction as the appointment, then published after the commit. If RabbitMQ is down, the booking still succeeds and the event is published later, so no event is lost.
27. *What does `prefetch_count=1` do?* The worker gets one message at a time. With several workers, work is shared fairly.

**Discovery and proxy**
28. *What does Consul do?* It's the service registry. Each instance registers its address, port and health check, and others ask it for healthy instances.
29. *What is a health check?* Consul calls `/health/` on each instance every 10 seconds. A failing instance is marked critical and no longer returned.
30. *Client-side or server-side discovery?* Both. Server-side: Traefik reads Consul and routes. Client-side: booking asks Consul for a directory instance and calls it directly.
31. *How does Traefik know the routes?* Through the Consul Catalog provider: the routes come from tags each service puts in its own registration. Nothing is edited in Traefik, and nothing restarts.
32. *How does load balancing work?* Two directory instances are registered under the same name. Traefik alternates between them (round robin), and the instance header proves it.
33. *How many Consul servers would you need in production?* An odd number for the Raft quorum. 3 servers tolerate 1 failure, 5 tolerate 2: 2f+1 servers for f failures. We use one, which is a stated limit.
34. *Traefik vs Nginx?* Traefik configures itself dynamically from a provider (here Consul), while Nginx uses static configuration files.

**Deployment and tests**
35. *How do you prove the multi-server deployment?* `check_deployment.py` lists every instance with its IP from Consul and Traefik (5 distinct hosts), plus screenshots and a photo, in `docs/deployment-proof/`.
36. *How does a service on another laptop get registered with the right address?* `run.ps1 -MyIp` advertises the laptop's IP. Consul checks it, and Traefik routes to it.
37. *How did you test?* 96 Django tests per service, plus a 15-check end-to-end test through Traefik, run on Linux and Windows, and manual resilience scenarios.
38. *How would you scale?* Horizontally: start another instance on another machine. It registers itself, and Traefik balances to it automatically. Directory would first need a shared database server instead of SQLite.
39. *What would you add next?* HTTPS, a Consul cluster with ACLs, PostgreSQL per service, monitoring (Prometheus, Grafana) and centralised logs.
40. *What was the hardest part?* Making the multi-machine setup reproducible: firewalls, advertised IPs, CSRF origins, and the RabbitMQ user. The scripts and the laptop cards came out of that.

---

## 10. Key phrases for the oral (French)

- « Chaque service possède sa propre base de données ; aucun service ne lit la base d'un autre. »
- « La garantie contre la double réservation est dans la base de données : une contrainte d'unicité partielle. »
- « La réservation est synchrone ; la notification est asynchrone, via RabbitMQ. »
- « Le message est acquitté manuellement, après traitement ; le consommateur est idempotent. »
- « Consul est le registre ; chaque service s'y enregistre avec un health check. »
- « Traefik est le point d'entrée unique ; il lit ses routes dans Consul, sans redémarrage. »
- « auth signe les jetons avec sa clé privée RS256 ; les autres services les vérifient localement. »
- « 401 : non authentifié ; 403 : authentifié mais non autorisé. »
- « Découverte côté serveur avec Traefik, découverte côté client entre booking et directory. »
