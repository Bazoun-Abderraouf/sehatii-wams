# Sehatii WAMS: architecture

A Python/Django microservices version of a core subset of Sehatii, a medical appointment booking platform for Algeria. Patients find private doctors by specialty and wilaya and book an in-person consultation in a free slot; doctors publish their weekly availability, see their agenda and can cancel; an administrator manages doctors; everyone is notified when an appointment is booked or cancelled.

Built only with what the course taught: Django, Django REST Framework, Simple JWT, Pika + RabbitMQ, Consul, Traefik.

![Architecture](diagrams/architecture.png)

## 1. Services

| Service | Port | Traefik route (`PathPrefix`) | Owns (its own SQLite database) | Talks to |
|---|---|---|---|---|
| auth-service | 8001 | `/api/auth` | accounts, roles (Django groups), JWT signing key | nobody |
| directory-service | 8002 (replica 8012) | `/api/directory` | specialties, 58 wilayas, doctor profiles, weekly availability | nobody |
| booking-service | 8003 | `/api/booking` | appointments, outbox of events | directory (sync, Consul discovery), RabbitMQ (publish) |
| notification-service | 8004 | `/api/notifications` | notifications | RabbitMQ (consume, worker) |
| ui-service | 8000 | `/` (priority 1) | Django sessions only | every API through Traefik (`GATEWAY_URL`), Consul (status page) |
| Traefik | 80, 8080 (dashboard) | - | - | Consul Catalog |
| Consul | 8500 (HTTP + UI), 8600 (DNS) | - | the registry | HTTP health checks to every instance |
| RabbitMQ | 5672 (AMQP), 15672 (management) | - | exchange `sehatii.events`, queue `notifications.appointments` | - |

Every service:
- is a Django project with one app (`accounts`, `directory`, `booking`, `notifications`, `portal`);
- answers `GET /health/` with `{"status": "ok", "service": ..., "instance": "<name>@<host>:<port>"}` at the root, outside the Traefik prefix, for Consul's health check;
- adds an `X-Sehatii-Instance` header to every response (middleware `sehatii_common.instance`), which makes load balancing visible;
- registers itself in Consul at start-up (`manage.py register_consul`) with its LAN address, an HTTP health check and the Traefik tags that create its route;
- runs under waitress, the same command on Windows and Linux.

Shared code lives in `libs/sehatii_common` (not a service): `consul.py` (register, discover), `keys.py` and `jwt_auth.py` (public key, role permissions), `events.py` (Pika publisher and queue declaration), `health.py`, `instance.py`, `conf.py` and `settings_base.py` (common settings). Each `manage.py` and `wsgi.py` put `libs/` on `sys.path`; no packaging.

**Why these boundaries.** Identity (auth) changes rarely and must be isolated because it holds the private key. The directory is read-heavy public reference data, the natural candidate for replication. Booking holds the only strongly consistent business rule (no double booking). Notification is a side effect that must not slow down or break booking, hence asynchronous. The UI is a separate client of the APIs, exactly like a mobile app would be. Each service owns its data (database per service) and the only links between them are HTTP calls with ids and RabbitMQ events.

## 2. Data per service

No foreign key crosses a service boundary: a service stores the other service's id as a plain integer, and copies the few fields it needs to display (a snapshot).

### auth-service: `accounts.Account` (custom user model)

| Field | Definition |
|---|---|
| `email` | `EmailField(unique=True)`, the `USERNAME_FIELD` |
| `full_name`, `phone` | `CharField(150)`, `CharField(20, blank=True)` |
| `role` | PATIENT, DOCTOR or ADMIN (default PATIENT) |
| `is_active`, `is_staff`, `date_joined`, `password`, `last_login` | standard (`AbstractBaseUser`, `PermissionsMixin`) |

`AccountManager(BaseUserManager)` provides `create_user` and `create_superuser`; `AUTH_USER_MODEL = "accounts.Account"` was set before the first migration. `save()` keeps exactly one group, the one named after the role. A `post_migrate` handler creates the groups `ADMIN` (add, change, delete, view account), `DOCTOR` and `PATIENT` (view account), and the first admin from `FIRST_ADMIN_EMAIL` / `FIRST_ADMIN_PASSWORD` (idempotent).

### directory-service

| Model | Fields |
|---|---|
| `Specialty` | `code` (unique slug), `name_fr` |
| `Wilaya` | `code` (1 to 58, unique), `name` |
| `DoctorProfile` | `account_id` (unique, the auth account id), `full_name`, `specialty` (FK), `wilaya` (FK), `address`, `phone`, `bio`, `consultation_fee_dzd` (Decimal), `slot_minutes` (15, 20, 30, 45 or 60; default 30), `is_active`, `created_at` |
| `WeeklyAvailability` | `doctor` (FK, `related_name="availabilities"`), `weekday` (0 = Monday ... 6 = Sunday), `start_time`, `end_time` |

A data migration loads the 58 wilayas (official numbers) and 12 specialties.

### booking-service

| Model | Fields |
|---|---|
| `Appointment` | `patient_account_id`, `patient_name`; snapshot of the doctor: `doctor_id`, `doctor_account_id`, `doctor_name`, `specialty_name`, `wilaya_name`; `start_at`, `end_at` (aware, stored UTC); `status` (BOOKED, CANCELLED_BY_PATIENT, CANCELLED_BY_DOCTOR, CANCELLED_BY_ADMIN); `cancel_reason`, `created_at`, `cancelled_at` |
| `OutboxEvent` | `event_id` (UUID, unique), `routing_key`, `payload` (JSON), `created_at`, `published_at` (null while pending) |

The double-booking guarantee is in the database: `UniqueConstraint(fields=["doctor_id", "start_at"], condition=Q(status="BOOKED"), name="one_booked_appointment_per_slot")`. A cancelled slot is free again because the constraint only covers BOOKED rows.

### notification-service

`Notification`: `event_id` (UUID), `recipient_account_id`, `kind` (APPOINTMENT_BOOKED, APPOINTMENT_CANCELLED), `title`, `body` (French), `appointment_id`, `created_at`, `read_at`. `UniqueConstraint(fields=["event_id", "recipient_account_id"])` makes the consumer idempotent.

### ui-service

Only Django's session table (the JWTs are kept server-side in the session).

**SQLite settings, every service:** `"OPTIONS": {"timeout": 20, "transaction_mode": "IMMEDIATE", "init_command": "PRAGMA journal_mode=WAL;"}`. Concurrent writers wait for each other instead of failing with "database is locked"; the losers of a booking race then hit the unique constraint and get a 409.

## 3. APIs

Authentication everywhere: `Authorization: Bearer <access token>`. 401 = not authenticated (no token, bad signature, expired); 403 = authenticated but the role is not allowed; 404 = the object exists but is outside the caller's queryset.

### auth-service (`/api/auth/`)

| Method and path | Who | What |
|---|---|---|
| `POST register/` | anyone | creates a PATIENT (`email`, `full_name`, `phone`, `password` >= 8 chars, write-only); 201; duplicate email 400 |
| `POST token/` | anyone | `{email, password}` -> `{access, refresh}`; wrong password or inactive account 401 |
| `POST token/refresh/` | anyone | `{refresh}` -> `{access}` |
| `GET me/` | authenticated | own account, never the password |
| `GET public-key/` | anyone | `{"alg": "RS256", "public_key": "<PEM>"}` |
| `accounts/` (ModelViewSet + DefaultRouter) | ADMIN | list (`?role=`), retrieve, create (any role, `set_password`), partial_update (`full_name`, `phone`, `is_active`, `role`), destroy refused with 405 (deactivate instead) |

Permissions on `accounts/`: `IsAdminRole` (custom `BasePermission`, `request.user.role == "ADMIN"`) and `DjangoModelPermissions` (the ADMIN group's model permissions). Custom claims added by a `TokenObtainPairSerializer` subclass: `role`, `email`, `full_name` (plus `user_id`).

### directory-service (`/api/directory/`)

| Method and path | Who | What |
|---|---|---|
| `GET specialties/`, `GET wilayas/` | anyone | ReadOnlyModelViewSet, not paginated |
| `GET doctors/?specialty=<code>&wilaya=<n>&q=<text>` | anyone | search, active doctors only, paginated by 10 (`?all=1` for an admin includes inactive ones) |
| `GET doctors/{id}/` | anyone | profile with nested `availabilities` and `slot_minutes` (inactive: 404, except for an admin) |
| `POST doctors/`, `PATCH doctors/{id}/` | ADMIN | create (unique `account_id`), edit including `is_active` |
| `GET`, `PATCH doctors/me/` (`@action`) | DOCTOR | own profile (found by `account_id` = token `user_id`); may change `bio`, `address`, `phone`, `consultation_fee_dzd`, `slot_minutes` |
| `GET doctors/by-account/{account_id}/` (`@action`) | ADMIN | the profile of an account (used by the UI and the seed script) |
| `availability/` (ModelViewSet) | DOCTOR | CRUD of own windows: `get_queryset()` filters on the doctor, `perform_create()` sets it |

`get_permissions()` per action: read actions `AllowAny`, the rest as above. Validation in `WeeklyAvailabilitySerializer.validate()`: `start_time < end_time`, length a multiple of `slot_minutes`, no overlap with the doctor's other windows that day. Changing `slot_minutes` is refused if an existing window would no longer be a multiple of it.

### booking-service (`/api/booking/`)

| Method and path | Who | What |
|---|---|---|
| `GET doctors/{doctor_id}/slots/?date=YYYY-MM-DD` | anyone | `{"doctor_id", "date", "slot_minutes", "slots": ["2026-12-15T09:00:00+01:00", ...]}`; unknown or inactive doctor 404; bad date 400; more than 60 days ahead 400 |
| `POST appointments/` | PATIENT | `{doctor_id, start_at}`; 201; not on the doctor's grid or in the past 400; slot already taken 409 `{"code": "SLOT_TAKEN"}` |
| `GET appointments/` | authenticated | PATIENT: own; DOCTOR: own (`doctor_account_id`); ADMIN: all. Filters `?status=`, `?date=`; ordered by `start_at`; paginated |
| `GET appointments/{id}/` | owner or ADMIN | others get 404 |
| `POST appointments/{id}/cancel/` (`@action`) | patient owner, doctor owner, ADMIN | `{reason}` required for a doctor or an admin; only from BOOKED, else 409 `NOT_CANCELLABLE`; a patient cannot cancel a past appointment (409) |

### notification-service (`/api/notifications/`)

`GET notifications/` (own, newest first, paginated), `GET notifications/unread-count/`, `POST notifications/{id}/read/`, `POST notifications/read-all/`. All authenticated; another user's notification is a 404.

### ui-service pages (French)

`/` search; `/medecins/<id>/` profile, date picker and free slots; `/medecins/<id>/reserver/` confirmation (asks for login first); `/connexion/`, `/inscription/`, `/deconnexion/` (POST); `/mes-rendez-vous/` (PATIENT); `/agenda/` (DOCTOR, cancel with a required reason); `/disponibilites/` and `/profil/` (DOCTOR); `/notifications/`; `/admin-portal/medecins/` (create a doctor: auth account then directory profile, with a retry page if the second step fails; deactivate and reactivate); `/admin-portal/rendez-vous/`; `/systeme/` (live status read from Consul).

## 4. Flows

### 4.1 Login

![Login](diagrams/seq_login.png)

The UI posts the login form (with `{% csrf_token %}`) to itself; it calls `POST /api/auth/token/` through Traefik, gets an access token (30 minutes) and a refresh token (1 day), both RS256-signed with the `role` claim, and keeps them in the server-side Django session. The browser only holds the HttpOnly session cookie. Every later call carries `Authorization: Bearer <access>`; each API verifies signature and expiry locally with the public key. On a 401 the UI refreshes the access token once; if that fails it clears the session and asks the user to log in again.

### 4.2 Search

UI -> Traefik -> directory (either instance, round robin; the `X-Sehatii-Instance` header shows which) -> paginated JSON -> template.

### 4.3 Booking, synchronous part

![Booking](diagrams/seq_booking.png)

1. UI -> Traefik -> booking `POST appointments/`.
2. Booking asks Consul for a passing directory instance (client-side discovery, `GET /v1/health/service/directory?passing=true`, cached 5 s) and calls it directly with a 3-second timeout. If Consul or the instance fails, it falls back to the gateway (`GATEWAY_URL`). The log says which path was used.
3. It checks that `start_at` is on the doctor's slot grid for that day (Africa/Algiers time) and not in the past (15-minute margin), otherwise 400.
4. In one `transaction.atomic()` it inserts the appointment and an `OutboxEvent`. If the slot is already BOOKED, the partial unique constraint raises `IntegrityError` and the answer is 409 `SLOT_TAKEN`; the failed transaction leaves nothing behind.
5. 201. The event is published after commit (`transaction.on_commit(publish_pending)`).

### 4.4 Booking, asynchronous part

![Async](diagrams/seq_async.png)

`publish_pending()` opens a Pika `BlockingConnection`, enables publisher confirms, declares the topic exchange `sehatii.events` (durable) and publishes each pending event with `delivery_mode=2` (persistent) and the routing key `appointment.booked` or `appointment.cancelled`, then marks it published. The durable queue `notifications.appointments` is bound with `appointment.*`. The worker (`manage.py consume_events`) uses `basic_qos(prefetch_count=1)`, `auto_ack=False`, creates the patient's and the doctor's notifications with `get_or_create` (idempotent), then `basic_ack`. A malformed message is rejected without requeue; a database error is requeued after 2 seconds. The UI's navigation badge shows the unread count.

Event payload:

```json
{
  "event_id": "<uuid>",
  "type": "appointment.booked",
  "occurred_at": "<ISO 8601>",
  "appointment": {"id": 1, "start_at": "...", "end_at": "...", "status": "BOOKED", "cancel_reason": ""},
  "patient": {"account_id": 7, "name": "..."},
  "doctor": {"id": 3, "account_id": 12, "name": "...", "specialty": "...", "wilaya": "..."},
  "cancelled_by": null
}
```

### 4.5 Resilience

| Failure | What happens | Verified |
|---|---|---|
| Notification worker stopped | Messages wait in the durable queue (visible in the RabbitMQ UI) and are processed when it restarts | yes, compose stack, stage 1 |
| RabbitMQ stopped | The booking still succeeds (201); the event stays pending in the outbox; it is published at the next publish or by `manage.py publish_outbox` | yes, compose stack, stage 1 |
| One directory instance stopped | Consul marks it critical, Traefik and booking stop using it, search keeps working on the other one | yes, compose stack, stage 1 |
| directory unreachable through Consul | booking falls back to the gateway | unit test |
| auth down | Existing tokens keep working everywhere (local validation); only login and refresh fail | by design |
| An API down | The UI shows "Service momentanément indisponible", not a crash | unit test |

### 4.6 Start-up: registration and discovery

Every service runs the same steps (`run.sh`, `run.ps1`, Docker `CMD`): `migrate`, `bootstrap` (idempotent initial data), `fetch_public_key` (not auth: discovers auth through Consul, falls back to the gateway, retries 60 s), `register_consul`, then waitress. Registration body:

```json
{"ID": "directory-192.168.1.23-8002", "Name": "directory", "Address": "192.168.1.23", "Port": 8002,
 "Tags": ["traefik.enable=true", "traefik.http.routers.directory.rule=PathPrefix(`/api/directory`)",
          "traefik.http.routers.directory.entrypoints=web",
          "traefik.http.services.directory.loadbalancer.healthcheck.path=/health/", "..."],
 "Check": {"HTTP": "http://192.168.1.23:8002/health/", "Interval": "10s", "Timeout": "3s",
           "DeregisterCriticalServiceAfter": "1m"}}
```

Traefik's Consul Catalog provider (`exposedByDefault: false`, refresh 5 s) turns the tags into routers and services within seconds, with no restart. Both directory instances register with the same name and tags, so Traefik balances them round robin.

## 5. Security

- JWT signed with RS256: only auth-service holds the private key (generated on its laptop by `scripts/gen_jwt_keys.py`, git-ignored). The other services verify locally with the public key, fetched from `GET /api/auth/public-key/` at start-up. No shared secret.
- Roles as a `role` claim, checked per action by custom permission classes (`HasRole("ADMIN")`, `IsDoctor`, `IsPatient`, `IsAdminRole`), plus Django groups and model permissions in auth-service.
- 401 vs 403 as above; owner-only querysets give 404 for someone else's data.
- Passwords hashed by Django (PBKDF2); never returned by any endpoint.
- The UI: CSRF tokens on every form, `CSRF_TRUSTED_ORIGINS` from `PUBLIC_ORIGINS`; the session cookie is HttpOnly; tokens never reach the browser; the `next` redirect is checked against the host.
- Secrets only in `.env` files (git-ignored); every service has a committed `.env.example`.
- RabbitMQ with a dedicated `sehatii` user, not `guest`.
- Known limits (perspectives): plain HTTP on the demo LAN, no HTTPS; Consul without ACLs; the Traefik dashboard in insecure mode; no refresh-token rotation or revocation (`ROTATE_REFRESH_TOKENS=False`); `ALLOWED_HOSTS = ["*"]` because services are reached only through Traefik and Consul on a private network.

## 6. Deployment

![Deployment](diagrams/deployment.png)

- Stage 2, one machine: `infra/docker-compose.yml` runs Consul, RabbitMQ, Traefik, the five services, a second directory instance and the notification worker.
- Stages 3 and 4, multi-server: the infra laptop runs `infra/docker-compose.infra.yml` (Consul, RabbitMQ, Traefik); every other laptop runs its service in a Python virtual environment with `setup` then `run`. See [DEPLOYMENT.md](DEPLOYMENT.md).

## 7. Decisions

| ID | Decision | Reason |
|---|---|---|
| WD-01 | Rebuild a minimal subset of Sehatii in Django; no code from the Spring version | the teacher requires Python/Django |
| WD-02 | Five services: auth, directory, booking, notification (API + worker), ui | covers every requirement with the fewest services |
| WD-03 | The UI is a Django template service calling the APIs server-side (backend-for-frontend), tokens in the Django session | "a classic web application"; no JavaScript build; CSRF handled by Django forms |
| WD-04 | Database per service, one SQLite file each | the pattern; nothing to install on the laptops |
| WD-05 | Double booking prevented by a partial unique constraint on (doctor, start) for BOOKED rows, on a fixed slot grid | the database is the guarantee |
| WD-06 | JWT RS256; only auth has the private key; others verify locally with the public key fetched through Consul | local validation, no shared secret, shows discovery |
| WD-07 | Roles PATIENT, DOCTOR, ADMIN: Django groups + model permissions in auth, a `role` claim elsewhere | course groups/permissions plus stateless checks |
| WD-08 | Patients self-register; doctors are created by an admin (UI: auth account, then directory profile); first admin from the environment | as in Sehatii |
| WD-09 | Topic exchange `sehatii.events`, keys `appointment.booked` / `appointment.cancelled`, durable queue `notifications.appointments` bound with `appointment.*`, persistent messages, manual ack, prefetch 1 | the course's patterns |
| WD-10 | Transactional outbox in booking, published after commit, retried at the next publish and by `publish_outbox` | an appointment is never lost because the broker is down |
| WD-11 | Idempotent consumer: unique (event_id, recipient) | at-least-once delivery |
| WD-12 | One Consul server (`-bootstrap-expect=1`); services self-register with an HTTP check and `DeregisterCriticalServiceAfter` | simplest working registry; 3 servers is stretch S2 |
| WD-13 | Discovery both ways: server-side (browser and UI through Traefik), client-side (booking -> directory through Consul) | the course's two kinds |
| WD-14 | Traefik v3, Consul Catalog provider, routes from tags, `exposedByDefault: false` | dynamic routing, no restart |
| WD-15 | Two directory instances behind Traefik; `X-Sehatii-Instance` header | visible round robin and failover |
| WD-16 | waitress for every service, whitenoise for the UI's static files | same command on Windows and Linux |
| WD-17 | Stage 2 in Docker Compose on one machine; multi-server: infra in Docker, services in venvs | fewest installs on the laptops |
| WD-18 | Africa/Algiers time zone; Sunday to Thursday working week; 30-minute default slots | Algerian context |
| WD-19 | Pinned versions: Python 3.13 (3.12+), Django 6.1.4, DRF 3.18.3, Simple JWT 5.5.1, pika 1.5.1, requests 2.34.2, waitress 3.0.2, whitenoise 6.12.0; images `hashicorp/consul:1.20`, `rabbitmq:4-management`, `traefik:v3.3`, `python:3.13-slim` (all checked to exist on 12 Dec 2026) | same versions everywhere |
| WD-20 | Out of scope: queue tickets, video and home consultations, reschedule, practitioner applications, reminders, SMS/email, payments, Prometheus, Grafana, ELK, Redis, replication, HTTPS | minimal but complete |
| WD-21 | The directory replica shares the first instance's database, so it runs on the same machine (compose: shared volume; multi-server: L3 runs ports 8002 and 8012 from the same folder). L6 runs only the UI | two instances with two separate SQLite files would hold different doctors (a doctor created through one instance would be a 404 on the other half of the time). A replica on another machine needs a shared database server; that is a perspective |
| WD-22 | `POST appointments/` checks only that `start_at` is on the doctor's grid and in the future (400 otherwise); an already-taken slot is rejected by the database constraint (409 `SLOT_TAKEN`) | one rule, one place: sequential and concurrent double bookings both give 409 |
| WD-23 | On the laptops, services build the RabbitMQ URL from `RABBITMQ_HOST` + `RABBITMQ_PASSWORD` (URL-encoded); Docker Compose passes a full `RABBITMQ_URL` | any password works; the infra IP comes from the run parameter |
| WD-24 | `run.sh` / `run.ps1` write `.env` once (secrets only) and always export the IP-based settings from their parameters | a new network or port needs no file edit |
| WD-25 | Deactivating a doctor in the UI updates both the directory profile (hidden from search) and the auth account (login blocked) | one admin action, consistent state |
