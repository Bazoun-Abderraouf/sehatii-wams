# Live demo script (about 12 minutes)

*Version française : [DEMO_SCRIPT.fr.md](DEMO_SCRIPT.fr.md).*

The demo runs on the real multi-server deployment: six laptops, one service each (see [LAPTOP_CARDS.en.md](LAPTOP_CARDS.en.md)). The **presenter** drives a browser on the projected laptop. **L1** (infrastructure) and the **L3 and L5 operators** act when the presenter calls them.

## Before the jury arrives (checklist)

- All six laptops are on the hotspot. On L1, `run_checks.ps1 -Seed` printed `15 passed, 0 failed` and `DISTINCT HOSTS: 5`.
- **The smoke test creates a test patient and a few appointments.** That's fine, but run the seed **after** any rehearsal, so the doctors exist.
- **Browser tabs open on the projected laptop:**
  1. `http://<L1-ip>/` (the site);
  2. Consul `http://<L1-ip>:8500/ui/dc1/services`;
  3. Traefik `http://<L1-ip>:8080/dashboard/`;
  4. RabbitMQ `http://<L1-ip>:15672/#/queues` (logged in as `sehatii`);
  5. a **private window** on `http://<L1-ip>/` (the second patient).
- **Accounts:**
  - patient `patient1@sehatii.demo` / `Patient2026`;
  - second patient `patient2@sehatii.demo` / `Patient2026`;
  - doctor `dr.amine.benali@sehatii.demo` / `Docteur2026`;
  - the admin, from the paper.
- **Pick the booking date the evening before:** a working day (Sunday to Thursday), not today, so no slot has passed. Use the same date all through the demo.

## How the slides fit in (about 14 minutes in total)

The slides are in `docs/presentation/` (`presentation_en.pptx` / `.pdf`, French: `presentation_fr`). The demo itself is the presentation; the slides frame it.

| When | Slides | What |
|---|---|---|
| 0:00 to 2:30 | 1 to 5 | Title and team, the problem, what the application does, the architecture, the five services. This replaces step 1 of the script |
| 2:30 to 12:30 | jump to 12 | In PowerPoint, type `12` then Enter. Then run steps 2 to 12 of the script, each about 1 minute 30 seconds later than its time in the table |
| 12:30 to 13:30 | 13, 14 | The limits and perspectives, then "Questions?" |

Slides 6 to 11 (security, booking, asynchronous flow, discovery, deployment, tests) are not presented one by one: the demo shows each of those points live. Keep them for the questions: when the jury asks about one of them, type its number and Enter. If time is short, skip step 11 (the admin pages) first, then step 8 (the cancellation).

## The script

| # | Time | Who | What to do and show | What to say |
|---|---|---|---|---|
| 1 | 0:00 | Presenter | The architecture diagram (report, chapter 2, or `docs/diagrams/architecture.png`) | "Sehatii lets patients in Algeria find a doctor and book an appointment. We split it into five Django services: auth, directory, booking, notification and the web UI. Each owns its own database, and they talk through REST and RabbitMQ, behind Traefik, with Consul as the registry." |
| 2 | 1:00 | Presenter, operators | Consul tab, Services: five services, all green, each with **its laptop's IP**; `directory` shows 2 instances | "Each service runs on its own laptop. Each one registered itself in Consul at startup, with a health check on `/health/`." Each operator raises a hand when their service is named. |
| 3 | 2:00 | Presenter | Traefik tab, HTTP Routers (`/api/auth`, `/api/directory`, ...), then HTTP Services, `directory@consulcatalog`: two servers | "Traefik is the single entry point. It reads its routes from Consul, with no configuration file to edit, and balances the two directory instances round robin." |
| 4 | 3:00 | Presenter | The site: search by specialty and wilaya, open a doctor, choose the date, show the free slots | "The UI is a classic Django application. It calls the APIs through Traefik; it never touches another service's database." |
| 5 | 4:00 | Presenter | Log in as `patient1`, pick a slot, **Confirmer le rendez-vous**, then the notification badge appears | "The booking is synchronous. The confirmation notification is asynchronous: booking-service publishes an event to RabbitMQ, and notification-service's worker consumes it." |
| 6 | 5:00 | Presenter | RabbitMQ tab: exchange `sehatii.events` (topic) and queue `notifications.appointments` (durable, 0 waiting) | "A topic exchange, a durable queue, persistent messages, and manual acknowledgement after processing." |
| 7 | 5:30 | Presenter | **Double booking:** in the private window, log in as `patient2`, open the **same doctor, same date**, and try **the same slot** (open its confirmation page in both windows first, then confirm in window 1, then window 2) | Window 2 shows "Ce créneau vient d'être réservé." "The guarantee is in the database: a unique constraint on doctor and start time for active appointments. Our test runs 10 simultaneous bookings of one slot: exactly one succeeds, nine get 409." |
| 8 | 6:30 | Presenter | Log out, log in as the doctor: **Agenda** on that date, the appointment; cancel it with a reason | The patient gets a cancellation notification with the reason. "Roles come from the JWT: a doctor sees only their own agenda; a patient gets 403 on the doctor's endpoints." |
| 9 | 7:30 | Presenter, **L5** | "L5, please stop your service" → L5 presses Ctrl+C. Book another slot as `patient1`: **it still works**. The RabbitMQ tab shows **1 message Ready**. "L5, start again" → the message is consumed and the notification appears | "That's loose coupling: booking doesn't wait for notification. The message waits safely in the queue. And if RabbitMQ itself were down, booking keeps the event in an outbox table and publishes it later." |
| 10 | 9:00 | Presenter, **L3** | "L3, stop the replica" → Ctrl+C in L3's second window. Consul: one directory instance turns red. Search on the site: **still works** | "Consul's health check removes the dead instance, and Traefik and booking only use healthy ones. That's resilience through redundancy." L3 then restarts it. |
| 11 | 10:00 | Presenter | Log in as the admin: **Système** page (the live view of Consul), then **Médecins** (create a doctor, if time allows) | "The admin page reads the registry live." |
| 12 | 10:45 | L1 | Run the checks live, on the projector: `powershell -ExecutionPolicy Bypass -File .\scripts\run_checks.ps1 -InfraIp <L1-ip>` (smoke test + deployment check, about 30 seconds) | `15 passed, 0 failed` and `DISTINCT HOSTS: 5`: "Every check in one run, on five separate machines." |
| 13 | 11:30 | Presenter | Conclusion: what's built, the limits (HTTP on the LAN, a single Consul server, SQLite per service) and the perspectives | Questions. |

## If something fails during the demo

| Problem | What to do |
|---|---|
| A service is red in Consul | The operator checks their window; if it's closed, they run the same `run` command again. Keep going with the other steps meanwhile |
| The notification doesn't appear | Show the RabbitMQ queue (the message is there), check L5's window ("worker ready"), and continue |
| The site shows "Service momentanément indisponible" | That's the UI's friendly page. Say so, and show which service is red in Consul |
| A POST gives 403 CSRF | The page wasn't opened as `http://<L1-ip>/`: reopen it with exactly that address |
| The network fails completely | Run everything on L1 with `docker compose -f infra\docker-compose.yml up -d --build` (DEPLOYMENT.md part A; it needs the service images, so build them once the evening before), and show `docs/deployment-proof/` as the proof of the multi-server run |
