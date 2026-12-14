# Live demo: the complete run (about 14 minutes)

*Version française : [DEMO_SCRIPT.fr.md](DEMO_SCRIPT.fr.md).*

This document is everything needed to present: the preparation, the slides, every demo step (where to click, what to show, what to say) and what to do if something goes wrong. The interface is in French, so button and page names are given as they appear on screen.

## The three modes

| | **Mode A: six laptops** (the real deployment) | **Mode C: two PCs** ([TWO_PC_SETUP.en.md](TWO_PC_SETUP.en.md)) | **Mode B: one laptop** (fallback, or rehearsal) |
|---|---|---|---|
| Start-up | [LAPTOP_CARDS.en.md](LAPTOP_CARDS.en.md): L1 runs `infra\start-infra.ps1`, L2 to L6 run `run.ps1` | PC1: `infra\start-infra.ps1`, then `scripts\start-services.ps1 -Services auth,ui`; PC2: `scripts\start-services.ps1 -Services directory,directory2,booking,notification` | `docker compose -f infra\docker-compose.yml up -d` on the presenter's laptop |
| Site address | `http://<L1-ip>/` | `http://<PC1-ip>/` | `http://localhost/` |
| Stop the worker (step 9) | L5 presses **Ctrl+C** | PC2: **Ctrl+C** in the "Sehatii notification :8004" window | `docker compose -f infra\docker-compose.yml stop notification-worker` |
| Restart it | L5 runs the same `run.ps1` command again | PC2: `scripts\start-services.ps1 -InfraIp <PC1-ip> -Services notification` | `docker compose -f infra\docker-compose.yml start notification-worker` |
| Stop the replica (step 10) | L3 presses **Ctrl+C in its second window** | PC2: **Ctrl+C** in the "Sehatii directory2 :8012" window | `docker compose -f infra\docker-compose.yml stop directory2` |
| Restart it | L3 runs `run.ps1 ... -Port 8012` again | PC2: `scripts\start-services.ps1 -InfraIp <PC1-ip> -Services directory2` | `docker compose -f infra\docker-compose.yml start directory2` |
| Final check (step 12) | `run_checks.ps1 -InfraIp <L1-ip>` → `DISTINCT HOSTS: 5` | `run_checks.ps1 -InfraIp <PC1-ip>` → `DISTINCT HOSTS: 2` | `run_checks.ps1 -InfraIp 127.0.0.1` → the addresses are container names: don't comment on `DISTINCT HOSTS` |

Throughout this document, **SITE** means `http://<L1-ip>` in mode A, `http://<PC1-ip>` in mode C and `http://localhost` in mode B. Always open the site with exactly that address: the CSRF protection checks it, and any other address gives a 403 on the forms.

In mode B, tell the jury honestly: "We're showing the single-machine mode: each service is a separate container, with its own database, registered in Consul and routed by Traefik. The multi-server deployment uses the same services, started on separate laptops; the proof is in `docs/deployment-proof/`."

## Roles

- **The presenter** speaks and drives the browser on the projected laptop (L1 in mode A, PC1 in mode C).
- **In mode C, PC2's operator** does steps 9 and 10 on PC2, when the presenter calls.
- **The L3 and L5 operators** (mode A) act only when the presenter calls them by name. The other operators raise a hand when their service is named in step 2.
- **Someone keeps time** during the rehearsal.

## Preparation (before the jury arrives)

1. **Everything is running.**
   - Mode A: the six laptops are on the same hotspot, the services were started in the order of the cards, and `run_checks.ps1 -InfraIp <L1-ip> -Seed` printed `15 passed, 0 failed`, `ALL PASSING: yes` and `DISTINCT HOSTS: 5`.
   - Mode C: both PCs are on the same hotspot, the services were started as in [TWO_PC_SETUP.en.md](TWO_PC_SETUP.en.md), and `run_checks.ps1 -InfraIp <PC1-ip> -Seed` printed `15 passed, 0 failed`, `ALL PASSING: yes` and `DISTINCT HOSTS: 2`.
   - Mode B: `docker compose -f infra\docker-compose.yml ps` shows 10 containers `Up`, and `run_checks.ps1 -InfraIp 127.0.0.1` printed `15 passed, 0 failed`. Add `-Seed` only if the volumes were wiped.
2. **The tabs, in this order, in the projected browser:**
   1. the site: `SITE/`;
   2. Consul: `SITE:8500/ui/dc1/services`;
   3. Traefik: `SITE:8080/dashboard/`;
   4. RabbitMQ: `SITE:15672/`, logged in as `sehatii` (password from the paper), **already on the queue's page**: *Queues and Streams* tab, then click `notifications.appointments`.
3. **A private window** (Ctrl+Shift+N) on `SITE/`, for the second patient. Don't log in yet.
4. **The slides** open full screen, on slide 1: `docs/presentation/presentation_fr.pptx` (modes A and B) or `presentation_2pc_fr.pptx` (mode C), or their PDF; English: `presentation_en` / `presentation_2pc_en`.
5. **A PowerShell window** open in the repository folder, for the commands of steps 9, 10 and 12.
6. **The accounts** (the paper):
   - patient 1: `patient1@sehatii.demo` / `Patient2026`;
   - patient 2: `patient2@sehatii.demo` / `Patient2026`;
   - doctor: `dr.amine.benali@sehatii.demo` / `Docteur2026`;
   - administrator: the email and password from the paper.
7. **The demo date:** the next working day (Sunday to Thursday), **not today**, so that no slot is already past. Keep it for the whole demo.
8. **After a rehearsal:** `patient1` already has appointments at some times. During the real demo, pick **different times** than in the rehearsal (or cancel the old appointments from *Mes rendez-vous*).

## Timing

| Time | What |
|---|---|
| 0:00 to 2:30 | Slides 1 to 5 |
| 2:30 | Go to slide 12 (type `12`, then Enter), switch to the browser |
| 2:30 to 12:30 | Demo steps 2 to 12 |
| 12:30 to 13:30 | Slides 13 and 14, then the questions |

Slides 6 to 11 are not presented one by one: the demo shows each of those points live. They are for the questions: type their number, then Enter. **If time is short,** skip step 11 (administrator) first, then step 8 (the doctor's cancellation).

---

## Part 1: the slides (2 minutes 30)

**Slide 1, title.** "Hello. We're group ING4 GL; our project is called Sehatii." Name the members.

**Slide 2, context.** "In Algeria, booking a private doctor mostly goes through the phone or the waiting room. The patient doesn't know which slots are free. Sehatii lets you find a doctor by specialty and wilaya, see their free slots and book online."

**Slide 3, what the application does.** "Three profiles: the patient searches and books; the doctor manages their agenda and availability; the administrator manages the doctors and sees the system's state."

**Slide 4, architecture.** "We split it into five Django microservices. In front of them, Traefik, the single entry point. Consul is the service registry. RabbitMQ carries the events. The services talk in REST and, for the notifications, asynchronously."

**Slide 5, the services.** "Each service owns its own database: auth for accounts and tokens, directory for doctors and their hours, booking for appointments, notification for notifications, and the web interface, which has no business data. No service reads another one's database."

Then: "Let's move to the demo." Type `12`, Enter, and switch to the browser.

---

## Part 2: the demo

### Step 2: Consul, the registry (1 minute)

- **Where:** Consul tab, *Services* page.
- **Show:** six services, all with a green tick: `auth`, `booking`, `consul`, `directory`, `notification`, `ui`. Click **`directory`**: **two instances**, with their address (in mode A, the IP of laptop L3; in mode C, PC2's; ports 8002 and 8012). Go back.
- **Say:** "Each service registered itself in Consul at startup, with its machine's address and a health check: Consul calls `/health/` every ten seconds. An instance that stops answering is taken out." In mode A: "Each service runs on its own laptop"; each operator raises a hand when their service is named. In mode C: "The services are spread over two machines: auth and the interface on this one, the business services on the other" (show PC2's IP in `directory`).

### Step 3: Traefik, the entry point (1 minute)

- **Where:** Traefik tab.
- **Do:** click **HTTP** at the top, then *Routers*.
- **Show:** the routes `PathPrefix(/api/auth)`, `/api/directory`, `/api/booking`, `/api/notifications`, and `/` for the interface. Then *Services*, click **`directory@consulcatalog`**: **two servers**.
- **Say:** "Traefik is the single entry point. It reads its routes from Consul: each service declares its route there with tags, we don't edit any configuration file, nothing restarts. It load-balances the two directory instances, round robin."

### Step 4: the site, search and slots (1 minute)

- **Where:** the site tab, home page (*Trouver un médecin*).
- **Do:** choose the specialty **Cardiologie** and the wilaya **Alger**, then **Rechercher**. Click the **Dr Amine Benali** card. In the date field, choose **the demo date**, then **Voir**.
- **Show:** the weekly hours, then the day's list of free slots.
- **Say:** "The interface is a classic Django application, with templates. It has no business database: it calls the APIs through Traefik. The slots are computed by booking, from the hours the doctor published in directory, minus the slots already taken."

### Step 5: the booking and the notification (1 minute)

- **Do:** click **Connexion** at the top and log in as `patient1`. Go back to Dr Amine Benali, the demo date, click a slot (for example **10:00**). On the *Confirmer le rendez-vous* page, click **Confirmer**.
- **Show:** the green message "Rendez-vous confirmé. Vous recevrez une notification." A few seconds later, in the menu, **Notifications** has a **1** badge. Click it: "Rendez-vous confirmé avec Dr Amine Benali le … à 10:00."
- **Say:** "The booking is synchronous: booking checks the slot and saves it. The notification is asynchronous: booking publishes an event to RabbitMQ, and notification-service's worker consumes it and creates the notification. Booking doesn't wait for notification."

### Step 6: RabbitMQ (30 seconds)

- **Where:** RabbitMQ tab, already on the `notifications.appointments` queue page.
- **Show:**
  - at the top: **Ready 0**, **Unacked 0** (nothing waiting, everything processed);
  - further down, the **Consumers** section: **one** consumer, with *Prefetch count* **1** and *Ack required* ticked;
  - then the **Exchanges** tab, click **`sehatii.events`**: *Type* **topic**; at the bottom, *Bindings*: to `notifications.appointments` with the key **`appointment.*`**. Go back to the queue page (*Queues and Streams* tab, click `notifications.appointments`) and **stay there** for step 9.
- **Say:** "booking publishes to a topic exchange, with the key `appointment.booked` or `appointment.cancelled`. The queue is durable, the messages are persistent, and the worker takes one message at a time and acknowledges it manually, after saving the notifications. If it crashes before that, RabbitMQ redelivers the message, and since the consumer is idempotent, there's no duplicate."

### Step 7: double booking (1 minute)

- **Do:**
  1. In the **private window**: **Connexion** as `patient2`.
  2. In **both windows**: open Dr Amine Benali, the demo date, and click **the same free slot** (for example **11:00**), up to the *Confirmer le rendez-vous* page. Don't confirm yet.
  3. In the normal window (`patient1`): **Confirmer**. Success.
  4. In the private window (`patient2`): **Confirmer**.
- **Show:** in the private window, the red message "Ce créneau vient d'être réservé. Choisissez-en un autre."
- **Say:** "Both patients saw the slot free at the same moment. The guarantee is in booking's database: a uniqueness constraint on the doctor and the start time, for active appointments. The second one gets a 409. Our test fires ten simultaneous bookings of the same slot: exactly one succeeds, the other nine get 409." Close the private window.

### Step 8: the doctor cancels (1 minute)

- **Do:** in the normal window, **Déconnexion**, then **Connexion** as the doctor (`dr.amine.benali@sehatii.demo`). Menu **Agenda**, choose the demo date, **Aller**.
- **Show:** the day's appointments (`patient1`'s 10:00 and 11:00). On the **10:00** one, type a reason (for example "Imprévu") in *Motif (obligatoire)*, then **Annuler**.
- **Then:** **Déconnexion**, **Connexion** as `patient1`, menu **Notifications**: "Rendez-vous du … à 10:00 annulé par le médecin. Motif : Imprévu"
- **Say:** "The roles come from the JWT, signed RS256 by auth. Each service verifies the token itself, with auth's public key. A doctor sees only their own agenda; a patient calling a doctor's API gets 403; a patient asking for someone else's appointment gets 404. The cancellation also goes through RabbitMQ."

### Step 9: the worker goes down, nothing is lost (1 minute 30)

- **Before:** RabbitMQ tab on the `notifications.appointments` queue page. Stay logged in as `patient1` on the site.
- **Do:**
  1. Mode A: "L5, stop your service" (L5: Ctrl+C). Mode C: "PC2, stop notification" (Ctrl+C in the "Sehatii notification :8004" window). Mode B: `docker compose -f infra\docker-compose.yml stop notification-worker`.
  2. RabbitMQ: the *Consumers* section is empty (**0 consumers**).
  3. On the site, as `patient1`: book another slot (for example **14:00**). **The booking succeeds.**
  4. RabbitMQ: **Ready goes to 1** (the page refreshes every 5 seconds; F5 if needed).
  5. Mode A: "L5, restart" (L5 runs the same command again). Mode C: "PC2, restart" (`powershell -ExecutionPolicy Bypass -File .\scripts\start-services.ps1 -InfraIp <PC1-ip> -Services notification`, in the repository folder on PC2). Mode B: `docker compose -f infra\docker-compose.yml start notification-worker`.
  6. RabbitMQ: the consumer is back, **Ready returns to 0**. On the site, the **Notifications** badge goes up: the 14:00 confirmation is there.
- **Say:** while Ready is at 1: "The notification service is stopped, and yet the booking worked: booking doesn't wait for notification, that's loose coupling. The message waits here, safely, in a durable queue." After the restart: "The worker came back and consumed it. Nothing is lost. And if RabbitMQ itself were down, booking keeps the event in an outbox table, in the same transaction as the appointment, and publishes it later."

### Step 10: a directory instance goes down (1 minute)

- **Before:** Consul tab, *Services* page, click `directory`.
- **Do:**
  1. Mode A: "L3, stop the replica" (L3: Ctrl+C **in the second window**, the port 8012 one). Mode C: "PC2, stop the replica" (Ctrl+C in the "Sehatii directory2 :8012" window). Mode B: `docker compose -f infra\docker-compose.yml stop directory2`.
  2. Wait 10 to 20 seconds: in Consul, one directory instance turns **red**.
  3. On the site: *Trouver un médecin*, run a search. **It still works.**
  4. Mode A: "L3, restart" (`run.ps1 ... -Port 8012`). Mode C: "PC2, restart" (`start-services.ps1 -InfraIp <PC1-ip> -Services directory2`). Mode B: `docker compose -f infra\docker-compose.yml start directory2`. The instance turns green again.
- **Say:** "Consul's health check marked the instance as critical. Traefik and booking only use healthy instances, so the traffic goes to the other one. That's resilience through redundancy, with nothing reconfigured."

### Step 11: the administrator (45 seconds, skip if short on time)

- **Do:** **Déconnexion**, then **Connexion** with the administrator account (the paper). Menu **Système**.
- **Show:** the live system state: each service, each instance, its address and health, read from Consul; RabbitMQ answering. Then the **Médecins** menu: the list, with doctor creation and deactivation.
- **Say:** "The administration page reads the Consul registry live. The administrator creates the doctors' accounts; a patient can only create a patient account."

### Step 12: all the checks, live (1 minute)

- **Where:** the PowerShell window, on the projector.
- **Do:**
  - Mode A: `powershell -ExecutionPolicy Bypass -File .\scripts\run_checks.ps1 -InfraIp <L1-ip>`
  - Mode C: `powershell -ExecutionPolicy Bypass -File .\scripts\run_checks.ps1 -InfraIp <PC1-ip>`
  - Mode B: `powershell -ExecutionPolicy Bypass -File .\scripts\run_checks.ps1 -InfraIp 127.0.0.1`
- **Say while it runs (about 30 seconds, it prints everything at the end):** "This script replays everything we just saw, through Traefik: registration, login, 401 and 403, search, slots, booking, ten simultaneous bookings, the RabbitMQ notification, cancellation, load balancing, and Consul's state."
- **Show:** `SMOKE SUMMARY: 15 passed, 0 failed`, then `ALL PASSING: yes`. Mode A: the instance table, each with its laptop's IP, and `DISTINCT HOSTS: 5`: "five distinct machines". Mode C: the two PCs' IPs, and `DISTINCT HOSTS: 2`: "two distinct machines".

---

## Part 3: the conclusion (1 minute)

Back to the slides: type `13`, Enter.

**Slide 13, limits and perspectives.** "Our limits, stated: HTTP on the local network, a single Consul server, SQLite per service. In production: HTTPS with Traefik, a three-server Consul cluster for the Raft quorum, PostgreSQL per service, and monitoring with Prometheus and Grafana."

**Slide 14.** "Thank you. We're ready for your questions."

For the questions: [TEAM_GUIDE.en.md](TEAM_GUIDE.en.md), section 9. To illustrate an answer, go to the matching slide: 6 security, 7 booking, 8 RabbitMQ, 9 Consul and Traefik, 10 deployment, 11 tests.

---

## If something goes wrong

| Problem | What to do |
|---|---|
| A service is red in Consul | Mode A: the operator looks at their window; if it's closed, they run the same command again. Mode C: run `start-services.ps1` again on the right PC with that service. Mode B: `docker compose -f infra\docker-compose.yml start <service>`. Carry on with the other steps meanwhile |
| The notification doesn't appear | Show the RabbitMQ queue (the message is there, *Ready* 1); check the worker is running; reload the notifications page |
| The site shows "Service momentanément indisponible" | That's the interface's planned error page: say so, and show in Consul which service is red |
| A form gives 403 | The site wasn't opened with exactly the SITE address: reopen it with that one |
| No free slot | The chosen date is today, or a Friday or Saturday: take the next day from Sunday to Thursday |
| "Ce créneau vient d'être réservé" at step 5 | The slot was taken during the rehearsal: pick another one |
| The network dies completely (mode A or C) | Switch to mode B on L1 (or PC1): `docker compose -f infra\docker-compose.infra.yml down`, then `docker compose -f infra\docker-compose.yml up -d`, wait a minute, and resume the demo at step 2, saying so honestly |

## After the demo

- Mode A: each operator presses Ctrl+C; on L1, `docker compose -f infra\docker-compose.infra.yml down`.
- Mode C: Ctrl+C in each service window, on both PCs; on PC1, `docker compose -f infra\docker-compose.infra.yml down`.
- Mode B: `docker compose -f infra\docker-compose.yml down`.

The data stays on each machine (or in the Docker volumes); nothing is lost.
