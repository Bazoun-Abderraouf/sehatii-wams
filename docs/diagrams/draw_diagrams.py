#!/usr/bin/env python3
"""Draws the project's diagrams as PNG files with matplotlib (no browser needed).

  python docs/diagrams/draw_diagrams.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

OUT = Path(__file__).resolve().parent
TEAL, BLUE, ORANGE, GREY, PURPLE, RED = "#0f766e", "#1d4ed8", "#c2410c", "#475569", "#7c3aed", "#b91c1c"
FILL = {TEAL: "#ccfbf1", BLUE: "#dbeafe", ORANGE: "#ffedd5", GREY: "#f1f5f9", PURPLE: "#ede9fe", RED: "#fee2e2"}

LANG = "fr"  # "fr" writes <name>.png (used by the report), "en" writes <name>_en.png
EN = {
    "Sehatii WAMS : architecture microservices": "Sehatii WAMS: microservices architecture",
    "Navigateur": "Browser", "patient, médecin, admin": "patient, doctor, admin",
    "registre, health checks, DNS :8600": "registry, health checks, DNS :8600",
    "comptes, rôles\nJWT RS256": "accounts, roles\nJWT RS256",
    ":8002 et :8012 (x2)\nspécialités, médecins": ":8002 and :8012 (x2)\nspecialties, doctors",
    "créneaux, RDV\noutbox": "slots, appointments\noutbox",
    "Routes Traefik (PathPrefix) : /  ·  /api/auth  ·  /api/directory  ·  /api/booking  ·  /api/notifications":
        "Traefik routes (PathPrefix): /  ·  /api/auth  ·  /api/directory  ·  /api/booking  ·  /api/notifications",
    "appels API via la passerelle": "API calls through the gateway",
    "découverte côté client :\nbooking → directory en direct": "client-side discovery:\nbooking → directory directly",
    "chaque service s'enregistre\n(PUT /v1/agent/service/register)\n+ health check /health/":
        "each service registers itself\n(PUT /v1/agent/service/register)\n+ health check /health/",
    "exchange topic sehatii.events  →  file durable notifications.appointments":
        "topic exchange sehatii.events  →  durable queue notifications.appointments",
    "publie appointment.booked / cancelled": "publishes appointment.booked / cancelled",
    "consomme (ack manuel)": "consumes (manual ack)",
    "Sécurité": "Security",
    "auth signe les JWT avec sa clé privée RS256.\nLes autres services récupèrent la clé publique\net vérifient les jetons localement (rôle dans le claim).":
        "auth signs the JWTs with its RS256 private key.\nThe other services fetch the public key\nand verify tokens locally (role in a claim).",
    "Déploiement multi-serveurs : un service par machine (même réseau Wi-Fi)":
        "Multi-server deployment: one service per machine (same Wi-Fi network)",
    "L1 : infrastructure (Windows, Docker Desktop)": "L1: infrastructure (Windows, Docker Desktop)",
    "L2 : auth-service": "L2: auth-service", "L3 : directory-service": "L3: directory-service",
    "L4 : booking-service": "L4: booking-service", "L5 : notification": "L5: notification", "L6 : ui-service": "L6: ui-service",
    "Windows · :8002 + réplique :8012": "Windows · :8002 + replica :8012",
    "enregistrement Consul (IP du portable) · health checks · routage Traefik · AMQP":
        "Consul registration (laptop IP) · health checks · Traefik routing · AMQP",
    "Navigateurs": "Browsers", "http://<IP de L1>/": "http://<L1 IP>/",
    "Ports ouverts : L1 80, 8080, 8500, 8600/udp, 5672, 15672 · chaque portable : le port de son service (pare-feu, profil Privé)":
        "Open ports: L1 80, 8080, 8500, 8600/udp, 5672, 15672 · each laptop: its service's port (firewall rule)",
    "Connexion (JWT RS256)": "Login (JWT RS256)",
    "POST /connexion/ (formulaire + csrf_token)": "POST /connexion/ (form + csrf_token)",
    "route PathPrefix(/api/auth)": "route PathPrefix(/api/auth)",
    "vérifie le mot de passe, signe avec la clé privée": "checks the password, signs with the private key",
    "{access (30 min), refresh (1 j)} claims: user_id, role": "{access (30 min), refresh (1 day)} claims: user_id, role",
    "jetons gardés dans la session Django": "tokens kept in the Django session",
    "cookie de session HttpOnly, redirection": "HttpOnly session cookie, redirect",
    "appel suivant : Authorization: Bearer <access>": "next call: Authorization: Bearer <access>",
    "vérifie signature + expiration avec la clé publique": "checks signature + expiry with the public key",
    "200, ou 401 → l'UI rafraîchit le jeton une fois": "200, or 401 → the UI refreshes the token once",
    "Réservation (partie synchrone)": "Booking (synchronous part)",
    "POST /medecins/3/reserver/ (confirmation)": "POST /medecins/3/reserver/ (confirmation)",
    "instances saines [(ip, port), ...]": "healthy instances [(ip, port), ...]",
    "profil + disponibilités": "profile + availability",
    "créneau sur la grille ? transaction : RDV + outbox": "slot on the grid? transaction: appointment + outbox",
    "contrainte unique partielle → 409 si déjà pris": "partial unique constraint → 409 if taken",
    "« Rendez-vous confirmé »": "\"Appointment confirmed\"",
    "Notification asynchrone (RabbitMQ)": "Asynchronous notification (RabbitMQ)",
    "file\nnotifications.appointments": "queue\nnotifications.appointments",
    "après commit : publish_pending()": "after commit: publish_pending()",
    "outbox.published_at = maintenant": "outbox.published_at = now",
    "livraison (prefetch_count=1)": "delivery (prefetch_count=1)",
    "get_or_create(event_id,\ndestinataire) x2": "get_or_create(event_id,\nrecipient) x2",
    "basic_ack (manuel)": "basic_ack (manual)",
    "badge : GET /api/notifications/\nunread-count/": "badge: GET /api/notifications/\nunread-count/",
    "Déploiement sur deux machines (même réseau Wi-Fi)": "Deployment on two machines (same Wi-Fi network)",
    "PC1 (Windows) : infrastructure, auth, interface": "PC1 (Windows): infrastructure, auth, interface",
    "PC2 (Windows) : les services métier": "PC2 (Windows): the business services",
    "Docker Desktop : Consul · RabbitMQ · Traefik": "Docker Desktop: Consul · RabbitMQ · Traefik",
    "venv · :8001 · JWT RS256": "venv · :8001 · JWT RS256",
    ":8002 + réplique :8012 (même base SQLite)": ":8002 + replica :8012 (same SQLite database)",
    "Traefik · AMQP": "Traefik · AMQP",
    "Traefik · AMQP (le worker consomme)": "Traefik · AMQP (the worker consumes)",
    "Traefik →\ndirectory": "Traefik →\ndirectory",
    "découverte côté client (Consul)": "client-side discovery (Consul)",
    "Chaque service s'enregistre dans Consul (PC1) avec l'IP de sa machine · ports ouverts : PC1 80, 8080, 8500, 5672, 15672, 8000, 8001 · PC2 8002, 8003, 8004, 8012":
        "Each service registers in Consul (PC1) with its machine's IP · open ports: PC1 80, 8080, 8500, 5672, 15672, 8000, 8001 · PC2 8002, 8003, 8004, 8012",
    "http://<IP de PC1>/": "http://<PC1 IP>/",
}


def t(text):
    return EN.get(text, text) if LANG == "en" else text



def box(ax, x, y, w, h, title, sub="", color=TEAL, fs=10):
    title, sub = t(title), t(sub)
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12",
                                fc=FILL[color], ec=color, lw=1.8))
    ax.text(x + w / 2, y + h / 2 + (0.13 if sub else 0), title, ha="center", va="center", fontsize=fs,
            fontweight="bold", color="#111827")
    if sub:
        ax.text(x + w / 2, y + h / 2 - 0.2, sub, ha="center", va="center", fontsize=fs - 2.5, color="#374151")


def arrow(ax, a, b, label="", color=GREY, style="-|>", ls="-", lw=1.5, fs=8, offset=(0, 0.12), rad=0.0):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle=style, mutation_scale=13, color=color, lw=lw, linestyle=ls,
                                 connectionstyle=f"arc3,rad={rad}"))
    label = t(label)
    if label:
        mx, my = (a[0] + b[0]) / 2 + offset[0], (a[1] + b[1]) / 2 + offset[1]
        ax.text(mx, my, label, ha="center", va="center", fontsize=fs, color=color,
                bbox=dict(fc="white", ec="none", pad=0.6, alpha=0.9))


def canvas(w, h, title):
    title = t(title)
    fig, ax = plt.subplots(figsize=(w, h), dpi=150)
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    ax.axis("off")
    ax.text(0.2, h - 0.35, title, fontsize=14, fontweight="bold", color="#111827", va="center")
    return fig, ax


def save(fig, name):
    if LANG == "en":
        name = name.replace(".png", "_en.png")
    fig.savefig(OUT / name, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("wrote", OUT / name)


def architecture():
    fig, ax = canvas(15, 9.4, "Sehatii WAMS : architecture microservices")
    box(ax, 0.4, 7.2, 2.2, 0.9, "Navigateur", "patient, médecin, admin", GREY)
    box(ax, 3.6, 7.2, 3.0, 0.9, "Traefik  :80", "reverse proxy, load balancer", ORANGE)
    box(ax, 3.6, 8.25, 3.0, 0.5, "dashboard :8080", "", ORANGE, fs=8)
    box(ax, 10.6, 7.2, 3.6, 0.9, "Consul  :8500", "registre, health checks, DNS :8600", PURPLE)
    arrow(ax, (2.6, 7.65), (3.6, 7.65), "HTTP")
    arrow(ax, (10.6, 7.8), (6.6, 7.8), "Consul Catalog (routes = tags)", PURPLE, offset=(0, 0.17))

    y = 4.7
    services = [
        (0.3, "ui-service :8000", "Django templates\nsession + JWT", TEAL),
        (3.2, "auth-service :8001", "comptes, rôles\nJWT RS256", BLUE),
        (6.1, "directory-service", ":8002 et :8012 (x2)\nspécialités, médecins", TEAL),
        (9.0, "booking-service :8003", "créneaux, RDV\noutbox", TEAL),
        (11.9, "notification :8004", "API + worker\nnotifications", TEAL),
    ]
    for x, title, s, c in services:
        box(ax, x, y, 2.6, 1.25, title, s, c, fs=9.5)
        ax.add_patch(FancyBboxPatch((x + 0.75, y - 1.15), 1.1, 0.65, boxstyle="round,pad=0.02", fc="#fefce8", ec="#a16207"))
        ax.text(x + 1.3, y - 0.82, "SQLite", ha="center", va="center", fontsize=8, color="#713f12")
        arrow(ax, (x + 1.3, y), (x + 1.3, y - 0.5), "", "#a16207", style="-", lw=1)
    for x, *_ in services:
        arrow(ax, (5.1, 7.2), (x + 1.3, y + 1.25), "", ORANGE, lw=1.2)
    ax.text(7.5, 0.35, t("Routes Traefik (PathPrefix) : /  ·  /api/auth  ·  /api/directory  ·  /api/booking  ·  /api/notifications"),
            fontsize=8.5, color=ORANGE, ha="center")
    arrow(ax, (1.6, y + 1.25), (4.4, 7.2), "appels API via la passerelle", TEAL, ls="--", offset=(-1.15, 0.05), rad=-0.25)
    # client-side discovery
    arrow(ax, (10.3, y + 1.25), (11.6, 7.2), "", PURPLE, ls="--")
    ax.text(9.4, 6.5, t("découverte côté client :\nbooking → directory en direct"), fontsize=7.5, color=PURPLE, ha="center")
    arrow(ax, (9.0, y + 0.55), (8.7, y + 0.55), "", TEAL)
    # register
    ax.text(13.3, 6.45, t("chaque service s'enregistre\n(PUT /v1/agent/service/register)\n+ health check /health/"), fontsize=7.5,
            color=PURPLE, ha="center")
    # RabbitMQ
    box(ax, 8.6, 1.1, 5.4, 1.15, "RabbitMQ :5672 (UI :15672)", "exchange topic sehatii.events  →  file durable notifications.appointments", ORANGE, fs=9.5)
    arrow(ax, (10.3, y - 1.15), (10.3, 2.25), "publie appointment.booked / cancelled", ORANGE, offset=(-1.1, 0))
    arrow(ax, (13.2, 2.25), (13.2, y - 1.15), "consomme (ack manuel)", ORANGE, offset=(0.95, 0))
    # JWT
    ax.add_patch(FancyBboxPatch((0.6, 1.1), 6.6, 1.5, boxstyle="round,pad=0.02,rounding_size=0.12", fc=FILL[BLUE], ec=BLUE, lw=1.8))
    ax.text(3.9, 2.3, t("Sécurité"), ha="center", va="center", fontsize=10, fontweight="bold")
    ax.text(3.9, 1.6, t("auth signe les JWT avec sa clé privée RS256.\nLes autres services récupèrent la clé publique\net vérifient les jetons localement (rôle dans le claim)."),
            ha="center", va="center", fontsize=8.5, color="#1e3a8a")
    save(fig, "architecture.png")


def deployment():
    fig, ax = canvas(15, 7.6, "Déploiement multi-serveurs : un service par machine (même réseau Wi-Fi)")
    box(ax, 4.6, 4.7, 5.8, 1.9, "L1 : infrastructure (Windows, Docker Desktop)",
        "Consul :8500 · RabbitMQ :5672 / :15672 · Traefik :80 / :8080", ORANGE)
    laptops = [
        (0.3, 1.3, "L2 : auth-service", "Windows · venv · :8001", BLUE),
        (3.3, 1.3, "L3 : directory-service", "Windows · :8002 + réplique :8012", TEAL),
        (6.3, 1.3, "L4 : booking-service", "Windows · venv · :8003", TEAL),
        (9.3, 1.3, "L5 : notification", "Windows · API :8004 + worker", TEAL),
        (12.3, 1.3, "L6 : ui-service", "Windows · venv · :8000", TEAL),
    ]
    for x, y, title, s, c in laptops:
        box(ax, x, y, 2.6, 1.3, title, s, c, fs=9)
        arrow(ax, (x + 1.3, y + 1.3), (7.5, 4.7), "", GREY, style="<|-|>", lw=1.1)
    ax.text(7.5, 3.55, t("enregistrement Consul (IP du portable) · health checks · routage Traefik · AMQP"), ha="center", fontsize=8.5,
            color=GREY, bbox=dict(fc="white", ec="none"))
    box(ax, 0.3, 5.0, 3.6, 1.3, "Navigateurs", "http://<IP de L1>/", GREY)
    arrow(ax, (3.9, 5.65), (4.6, 5.65), "HTTP :80", ORANGE)
    ax.text(7.5, 0.6, t("Ports ouverts : L1 80, 8080, 8500, 8600/udp, 5672, 15672 · chaque portable : le port de son service (pare-feu, profil Privé)"),
            ha="center", fontsize=8.5, color=GREY)
    save(fig, "deployment.png")


def frame(ax, x, y, w, h, label, color):
    """A dashed outline around everything that runs on one machine; its label sits at the bottom."""
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.2",
                                fc="none", ec=color, lw=1.6, ls="--"))
    ax.text(x + 0.25, y + 0.25, t(label), fontsize=11, fontweight="bold", color=color, va="center")


def deployment_2pc():
    fig, ax = canvas(15, 8.6, "Déploiement sur deux machines (même réseau Wi-Fi)")
    box(ax, 0.5, 7.05, 3.0, 0.75, "Navigateurs", "http://<IP de PC1>/", GREY, fs=9)
    frame(ax, 0.2, 0.9, 6.9, 5.9, "PC1 (Windows) : infrastructure, auth, interface", ORANGE)
    box(ax, 0.5, 4.3, 6.3, 1.3, "Docker Desktop : Consul · RabbitMQ · Traefik",
        ":8500 · :5672 / :15672 · :80 / :8080", ORANGE)
    box(ax, 0.5, 1.5, 2.9, 1.4, "auth-service", "venv · :8001 · JWT RS256", BLUE, fs=10)
    box(ax, 3.9, 1.5, 2.9, 1.4, "ui-service", "venv · :8000 · templates", TEAL, fs=10)
    arrow(ax, (2.0, 7.05), (2.0, 5.6), "HTTP :80", ORANGE, fs=8, offset=(0.55, 0))
    arrow(ax, (1.95, 4.3), (1.95, 2.9), "Traefik → auth", ORANGE, fs=8, offset=(0, 0))
    arrow(ax, (5.35, 4.3), (5.35, 2.9), "Traefik → ui", ORANGE, fs=8, offset=(0, 0))
    frame(ax, 7.9, 0.9, 6.9, 5.9, "PC2 (Windows) : les services métier", TEAL)
    box(ax, 8.2, 4.3, 2.9, 1.4, "booking-service", "venv · :8003 · outbox", TEAL, fs=10)
    box(ax, 11.6, 4.3, 2.9, 1.4, "notification-service", "API :8004 + worker", TEAL, fs=10)
    box(ax, 8.2, 1.5, 6.3, 1.4, "directory-service", ":8002 + réplique :8012 (même base SQLite)", TEAL)
    arrow(ax, (6.8, 4.95), (8.2, 4.95), "", ORANGE, style="<|-|>")
    ax.text(7.5, 5.25, t("Traefik · AMQP"), fontsize=8, color=ORANGE, ha="center",
            bbox=dict(fc="white", ec="none", pad=0.4, alpha=0.9))
    arrow(ax, (6.8, 5.45), (13.05, 5.7), "", ORANGE, style="<|-|>", rad=-0.22)
    ax.text(10.5, 6.45, t("Traefik · AMQP (le worker consomme)"), fontsize=8, color=ORANGE, ha="center",
            bbox=dict(fc="white", ec="none", pad=0.4, alpha=0.9))
    arrow(ax, (6.8, 4.4), (8.6, 2.9), "", ORANGE)
    ax.text(7.5, 3.4, t("Traefik →\ndirectory"), fontsize=8, color=ORANGE, ha="center",
            bbox=dict(fc="white", ec="none", pad=0.4, alpha=0.9))
    arrow(ax, (9.65, 4.3), (9.65, 2.9), "", TEAL, lw=1.3)
    ax.text(10.05, 3.6, t("découverte côté client (Consul)"), fontsize=8, color=TEAL, ha="left",
            bbox=dict(fc="white", ec="none", pad=0.4, alpha=0.9))
    ax.text(7.5, 0.45, t("Chaque service s'enregistre dans Consul (PC1) avec l'IP de sa machine · ports ouverts : PC1 80, 8080, 8500, 5672, 15672, 8000, 8001 · PC2 8002, 8003, 8004, 8012"),
            ha="center", fontsize=8.5, color=GREY)
    save(fig, "deployment_2pc.png")


def sequence(name, title, actors, steps, height=None, col=2.6, box_h=0.6, last_label_left=False):
    """A sequence diagram. Actor labels and step labels may hold a line break;
    a two-line step label gets extra vertical room."""
    n = len(steps)
    extra = sum(0.25 for s in steps if "\n" in t(s[2]))
    h = height or (2.0 + 0.55 * n + extra + (box_h - 0.6))
    w = col * len(actors) + 0.6
    fig, ax = canvas(w, h, title)
    xs = {}
    top = h - 0.75 - box_h
    last = actors[-1][0]
    for i, (key, label, color) in enumerate(actors):
        x = 0.6 + i * col
        bw = col - 0.6
        xs[key] = x + bw / 2
        box(ax, x, top, bw, box_h, label, "", color, fs=8.5)
        ax.plot([x + bw / 2, x + bw / 2], [0.3, top], color="#cbd5e1", lw=1, ls="--", zorder=0)
    y = top - 0.5
    for i, (a, b, text, color, dashed) in enumerate(steps, 1):
        label = f"{i}. {t(text)}"
        if "\n" in label:
            y -= 0.25
        if a == b:
            ax.add_patch(FancyArrowPatch((xs[a], y), (xs[a], y - 0.3), arrowstyle="-|>", mutation_scale=10,
                                         connectionstyle="arc3,rad=-1.6", color=color, lw=1.3))
            if a == last and last_label_left:
                ax.text(xs[a] - 0.15, y - 0.12, label, fontsize=8, color=color, va="center", ha="right")
            else:
                ax.text(xs[a] + 0.35, y - 0.12, label, fontsize=8, color=color, va="center")
        else:
            arrow(ax, (xs[a], y), (xs[b], y), "", color, ls="--" if dashed else "-", lw=1.3)
            if "\n" in label:
                ax.text((xs[a] + xs[b]) / 2, y + 0.07, label, ha="center", va="bottom", fontsize=8, color=color,
                        linespacing=1.3, bbox=dict(fc="white", ec="none", pad=0.4, alpha=0.9))
            else:
                ax.text((xs[a] + xs[b]) / 2, y + 0.11, label, ha="center", fontsize=8, color=color,
                        bbox=dict(fc="white", ec="none", pad=0.4, alpha=0.9))
        y -= 0.55
    save(fig, name)


def sequences():
    sequence("seq_login.png", "Connexion (JWT RS256)", [
        ("b", "Navigateur", GREY), ("ui", "ui-service", TEAL), ("t", "Traefik", ORANGE),
        ("a", "auth-service", BLUE), ("d", "booking / directory", TEAL)], [
        ("b", "ui", "POST /connexion/ (formulaire + csrf_token)", GREY, False),
        ("ui", "t", "POST /api/auth/token/ {email, password}", TEAL, False),
        ("t", "a", "route PathPrefix(/api/auth)", ORANGE, False),
        ("a", "a", "vérifie le mot de passe, signe avec la clé privée", BLUE, False),
        ("a", "ui", "{access (30 min), refresh (1 j)} claims: user_id, role", BLUE, True),
        ("ui", "ui", "jetons gardés dans la session Django", TEAL, False),
        ("ui", "b", "cookie de session HttpOnly, redirection", TEAL, True),
        ("ui", "d", "appel suivant : Authorization: Bearer <access>", TEAL, False),
        ("d", "d", "vérifie signature + expiration avec la clé publique", TEAL, False),
        ("d", "ui", "200, ou 401 → l'UI rafraîchit le jeton une fois", TEAL, True),
    ])
    sequence("seq_booking.png", "Réservation (partie synchrone)", [
        ("b", "Navigateur", GREY), ("ui", "ui-service", TEAL), ("t", "Traefik", ORANGE),
        ("bk", "booking-service", TEAL), ("c", "Consul", PURPLE), ("dir", "directory (x2)", TEAL)], [
        ("b", "ui", "POST /medecins/3/reserver/ (confirmation)", GREY, False),
        ("ui", "t", "POST /api/booking/appointments/ {doctor_id, start_at}", TEAL, False),
        ("t", "bk", "route /api/booking", ORANGE, False),
        ("bk", "c", "GET /v1/health/service/directory?passing", PURPLE, False),
        ("c", "bk", "instances saines [(ip, port), ...]", PURPLE, True),
        ("bk", "dir", "GET /api/directory/doctors/3/ (timeout 3 s)", TEAL, False),
        ("dir", "bk", "profil + disponibilités", TEAL, True),
        ("bk", "bk", "créneau sur la grille ? transaction : RDV + outbox", TEAL, False),
        ("bk", "bk", "contrainte unique partielle → 409 si déjà pris", RED, False),
        ("bk", "ui", "201 Created", TEAL, True),
        ("ui", "b", "« Rendez-vous confirmé »", TEAL, True),
    ])
    sequence("seq_async.png", "Notification asynchrone (RabbitMQ)", [
        ("bk", "booking-service", TEAL), ("x", "exchange\nsehatii.events", ORANGE),
        ("q", "file\nnotifications.appointments", ORANGE), ("w", "notification\n(worker)", TEAL),
        ("db", "notification\n(SQLite)", GREY), ("ui", "ui-service", TEAL)], [
        ("bk", "bk", "après commit : publish_pending()", TEAL, False),
        ("bk", "x", "basic_publish appointment.booked\n(delivery_mode=2, confirm)", ORANGE, False),
        ("bk", "bk", "outbox.published_at = maintenant", TEAL, False),
        ("x", "q", "binding appointment.*", ORANGE, False),
        ("q", "w", "livraison (prefetch_count=1)", ORANGE, False),
        ("w", "db", "get_or_create(event_id,\ndestinataire) x2", TEAL, False),
        ("w", "q", "basic_ack (manuel)", ORANGE, True),
        ("ui", "ui", "badge : GET /api/notifications/\nunread-count/", TEAL, False),
    ], col=3.3, box_h=0.85, last_label_left=True)


if __name__ == "__main__":
    for LANG in ("fr", "en"):
        architecture()
        deployment()
        deployment_2pc()
        sequences()
