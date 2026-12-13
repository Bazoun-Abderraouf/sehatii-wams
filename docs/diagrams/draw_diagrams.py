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


def box(ax, x, y, w, h, title, sub="", color=TEAL, fs=10):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12",
                                fc=FILL[color], ec=color, lw=1.8))
    ax.text(x + w / 2, y + h / 2 + (0.13 if sub else 0), title, ha="center", va="center", fontsize=fs,
            fontweight="bold", color="#111827")
    if sub:
        ax.text(x + w / 2, y + h / 2 - 0.2, sub, ha="center", va="center", fontsize=fs - 2.5, color="#374151")


def arrow(ax, a, b, label="", color=GREY, style="-|>", ls="-", lw=1.5, fs=8, offset=(0, 0.12), rad=0.0):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle=style, mutation_scale=13, color=color, lw=lw, linestyle=ls,
                                 connectionstyle=f"arc3,rad={rad}"))
    if label:
        mx, my = (a[0] + b[0]) / 2 + offset[0], (a[1] + b[1]) / 2 + offset[1]
        ax.text(mx, my, label, ha="center", va="center", fontsize=fs, color=color,
                bbox=dict(fc="white", ec="none", pad=0.6, alpha=0.9))


def canvas(w, h, title):
    fig, ax = plt.subplots(figsize=(w, h), dpi=150)
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    ax.axis("off")
    ax.text(0.2, h - 0.35, title, fontsize=14, fontweight="bold", color="#111827", va="center")
    return fig, ax


def save(fig, name):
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
    for x, t, s, c in services:
        box(ax, x, y, 2.6, 1.25, t, s.replace("\n", "  ·  ") if False else s, c, fs=9.5)
        ax.add_patch(FancyBboxPatch((x + 0.75, y - 1.15), 1.1, 0.65, boxstyle="round,pad=0.02", fc="#fefce8", ec="#a16207"))
        ax.text(x + 1.3, y - 0.82, "SQLite", ha="center", va="center", fontsize=8, color="#713f12")
        arrow(ax, (x + 1.3, y), (x + 1.3, y - 0.5), "", "#a16207", style="-", lw=1)
    for x, *_ in services:
        arrow(ax, (5.1, 7.2), (x + 1.3, y + 1.25), "", ORANGE, lw=1.2)
    ax.text(7.5, 0.35, "Routes Traefik (PathPrefix) : /  ·  /api/auth  ·  /api/directory  ·  /api/booking  ·  /api/notifications",
            fontsize=8.5, color=ORANGE, ha="center")
    arrow(ax, (1.6, y + 1.25), (4.4, 7.2), "appels API via la passerelle", TEAL, ls="--", offset=(-1.15, 0.05), rad=-0.25)
    # client-side discovery
    arrow(ax, (10.3, y + 1.25), (11.6, 7.2), "", PURPLE, ls="--")
    ax.text(9.4, 6.5, "découverte côté client :\nbooking → directory en direct", fontsize=7.5, color=PURPLE, ha="center")
    arrow(ax, (9.0, y + 0.55), (8.7, y + 0.55), "", TEAL)
    # register
    ax.text(13.3, 6.45, "chaque service s'enregistre\n(PUT /v1/agent/service/register)\n+ health check /health/", fontsize=7.5,
            color=PURPLE, ha="center")
    # RabbitMQ
    box(ax, 8.6, 1.1, 5.4, 1.15, "RabbitMQ :5672 (UI :15672)", "exchange topic sehatii.events  →  file durable notifications.appointments", ORANGE, fs=9.5)
    arrow(ax, (10.3, y - 1.15), (10.3, 2.25), "publie appointment.booked / cancelled", ORANGE, offset=(-1.1, 0))
    arrow(ax, (13.2, 2.25), (13.2, y - 1.15), "consomme (ack manuel)", ORANGE, offset=(0.95, 0))
    # JWT
    ax.add_patch(FancyBboxPatch((0.6, 1.1), 6.6, 1.5, boxstyle="round,pad=0.02,rounding_size=0.12", fc=FILL[BLUE], ec=BLUE, lw=1.8))
    ax.text(3.9, 2.3, "Sécurité", ha="center", va="center", fontsize=10, fontweight="bold")
    ax.text(3.9, 1.6, "auth signe les JWT avec sa clé privée RS256.\nLes autres services récupèrent la clé publique\net vérifient les jetons localement (rôle dans le claim).",
            ha="center", va="center", fontsize=8.5, color="#1e3a8a")
    save(fig, "architecture.png")


def deployment():
    fig, ax = canvas(15, 7.6, "Déploiement multi-serveurs : un service par machine (même réseau Wi-Fi)")
    box(ax, 5.2, 4.7, 4.6, 1.9, "L1 : infrastructure (Fedora, Docker)",
        "Consul :8500 · RabbitMQ :5672 / :15672 · Traefik :80 / :8080", ORANGE)
    laptops = [
        (0.3, 1.3, "L2 : auth-service", "Windows · venv · :8001", BLUE),
        (3.3, 1.3, "L3 : directory-service", "Windows · :8002 + réplique :8012", TEAL),
        (6.3, 1.3, "L4 : booking-service", "Windows · venv · :8003", TEAL),
        (9.3, 1.3, "L5 : notification", "Windows · API :8004 + worker", TEAL),
        (12.3, 1.3, "L6 : ui-service", "Arch Linux · venv · :8000", TEAL),
    ]
    for x, y, t, s, c in laptops:
        box(ax, x, y, 2.6, 1.3, t, s, c, fs=9)
        arrow(ax, (x + 1.3, y + 1.3), (7.5, 4.7), "", GREY, style="<|-|>", lw=1.1)
    ax.text(7.5, 3.55, "enregistrement Consul (IP du portable) · health checks · routage Traefik · AMQP", ha="center", fontsize=8.5,
            color=GREY, bbox=dict(fc="white", ec="none"))
    box(ax, 0.3, 5.0, 3.6, 1.3, "Navigateurs", "http://<IP de L1>/", GREY)
    arrow(ax, (3.9, 5.65), (5.2, 5.65), "HTTP :80", ORANGE)
    ax.text(7.5, 0.6, "Ports ouverts : L1 80, 8080, 8500, 8600/udp, 5672, 15672 · chaque portable : le port de son service (pare-feu, profil Privé)",
            ha="center", fontsize=8.5, color=GREY)
    save(fig, "deployment.png")


def sequence(name, title, actors, steps, height=None):
    n = len(steps)
    h = height or (2.0 + 0.55 * n)
    w = 2.6 * len(actors) + 0.6
    fig, ax = canvas(w, h, title)
    xs = {}
    for i, (key, label, color) in enumerate(actors):
        x = 0.6 + i * 2.6
        xs[key] = x + 1.0
        box(ax, x, h - 1.35, 2.0, 0.6, label, "", color, fs=8.5)
        ax.plot([x + 1.0, x + 1.0], [0.3, h - 1.35], color="#cbd5e1", lw=1, ls="--", zorder=0)
    y = h - 1.85
    for i, (a, b, text, color, dashed) in enumerate(steps, 1):
        label = f"{i}. {text}"
        if a == b:
            ax.add_patch(FancyArrowPatch((xs[a], y), (xs[a], y - 0.3), arrowstyle="-|>", mutation_scale=10,
                                         connectionstyle="arc3,rad=-1.6", color=color, lw=1.3))
            ax.text(xs[a] + 0.35, y - 0.12, label, fontsize=8, color=color, va="center")
        else:
            arrow(ax, (xs[a], y), (xs[b], y), "", color, ls="--" if dashed else "-", lw=1.3)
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
        ("bk", "booking-service", TEAL), ("x", "exchange sehatii.events", ORANGE),
        ("q", "file notifications.appointments", ORANGE), ("w", "worker notification", TEAL),
        ("db", "SQLite notification", GREY), ("ui", "ui-service", TEAL)], [
        ("bk", "bk", "après commit : publish_pending()", TEAL, False),
        ("bk", "x", "basic_publish appointment.booked (delivery_mode=2, confirm)", ORANGE, False),
        ("bk", "bk", "outbox.published_at = maintenant", TEAL, False),
        ("x", "q", "binding appointment.*", ORANGE, False),
        ("q", "w", "livraison (prefetch_count=1)", ORANGE, False),
        ("w", "db", "get_or_create(event_id, destinataire) x2", TEAL, False),
        ("w", "q", "basic_ack (manuel)", ORANGE, True),
        ("ui", "ui", "badge : GET /api/notifications/.../unread-count/", TEAL, False),
    ])


if __name__ == "__main__":
    architecture()
    deployment()
    sequences()
