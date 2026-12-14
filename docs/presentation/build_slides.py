#!/usr/bin/env python3
"""Builds the presentation slides in French and English (python-pptx).

  pip install python-pptx pillow
  python docs/presentation/build_slides.py

Writes docs/presentation/presentation_fr.pptx and presentation_en.pptx (six laptops),
and presentation_2pc_fr.pptx and presentation_2pc_en.pptx (the same deck for the two-PC setup:
only the deployment slide and two lines of the live-demo slide differ).
Export to PDF with PowerPoint (File, Export) or LibreOffice:
  soffice --headless --convert-to pdf --outdir docs/presentation docs/presentation/presentation_fr.pptx
"""
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Inches, Pt

HERE = Path(__file__).resolve().parent
DOCS = HERE.parent
DIAG = DOCS / "diagrams"
IMG = DOCS / "report" / "img"

TEAL = RGBColor(0x0F, 0x76, 0x6E)
DARK = RGBColor(0x11, 0x18, 0x27)
GREY = RGBColor(0x47, 0x55, 0x69)
LIGHT = RGBColor(0xCC, 0xFB, 0xF1)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
FONT = "Calibri"

W, H = Inches(13.333), Inches(7.5)

TEAM = ("Bazoun Abderraouf · Aissaoui Djamel Eddine · Bouchiouani Abderrahmane · "
        "Boudhane Zakaria · Kendel Yasser · Richi Amine")


def diagram(name, lang):
    return DIAG / (name if lang == "fr" else name.replace(".png", "_en.png"))


def content(lang):
    fr = lang == "fr"
    return [
        {"kind": "title",
         "title": "Sehatii : pipeline microservices complet" if fr else "Sehatii: a complete microservices pipeline",
         "sub": ("Prise de rendez-vous médicaux en Algérie" if fr else "Medical appointment booking in Algeria"),
         "foot": ("WAMS · ING4 Génie Logiciel · UMBB · 14 décembre 2026" if fr
                  else "WAMS · ING4 Software Engineering · UMBB · 14 December 2026")},
        {"title": "Contexte et problématique" if fr else "Context and problem",
         "bullets": ([
             "En Algérie, prendre rendez-vous chez un médecin privé passe surtout par le téléphone ou la file d'attente.",
             "Le patient ne sait pas quels créneaux sont libres ; le médecin gère son agenda à la main.",
             "Sehatii : trouver un médecin par spécialité et wilaya, voir ses créneaux libres, réserver en ligne.",
             "Trois profils : patient, médecin, administrateur.",
             "Objectif du projet : le construire comme un vrai pipeline microservices, déployé sur plusieurs machines.",
         ] if fr else [
             "In Algeria, booking a private doctor mostly means phoning or waiting in line.",
             "Patients can't see which slots are free; doctors manage their agenda by hand.",
             "Sehatii: find a doctor by specialty and wilaya, see their free slots, book online.",
             "Three roles: patient, doctor, administrator.",
             "The project's goal: build it as a real microservices pipeline, deployed on several machines.",
         ])},
        {"title": "Ce que fait l'application" if fr else "What the application does",
         "bullets": ([
             "Patient : recherche, créneaux libres, réservation, annulation, notifications.",
             "Médecin : agenda du jour, disponibilités hebdomadaires, annulation avec motif.",
             "Administrateur : création et désactivation des médecins, tous les rendez-vous, état du système.",
             "Hors périmètre : paiement, téléconsultation, SMS et e-mails réels.",
         ] if fr else [
             "Patient: search, free slots, booking, cancellation, notifications.",
             "Doctor: daily agenda, weekly availability, cancellation with a reason.",
             "Administrator: create and deactivate doctors, all appointments, system status.",
             "Out of scope: payment, video consultations, real SMS and email.",
         ]),
         "image": IMG / "ui-03-medecin-creneaux.png", "image_side": True},
        {"title": "Architecture" if fr else "Architecture",
         "image": diagram("architecture.png", lang), "full": True},
        {"title": "Cinq services, une base de données chacun" if fr else "Five services, one database each",
         "table": ([["Service", "Rôle", "Port"]] if fr else [["Service", "Role", "Port"]]) + ([
             ["auth-service", "comptes, rôles, émission des JWT (RS256)", "8001"],
             ["directory-service (x2)", "spécialités, wilayas, médecins, disponibilités", "8002 / 8012"],
             ["booking-service", "créneaux, rendez-vous, outbox d'événements", "8003"],
             ["notification-service", "API des notifications + worker RabbitMQ", "8004"],
             ["ui-service", "interface web Django (templates)", "8000"],
         ] if fr else [
             ["auth-service", "accounts, roles, issuing JWTs (RS256)", "8001"],
             ["directory-service (x2)", "specialties, wilayas, doctors, availability", "8002 / 8012"],
             ["booking-service", "slots, appointments, event outbox", "8003"],
             ["notification-service", "notifications API + RabbitMQ worker", "8004"],
             ["ui-service", "Django web interface (templates)", "8000"],
         ]),
         "note": ("Django 6.1 · Django REST Framework · Simple JWT · Pika · Consul · Traefik. "
                  "Aucune clé étrangère entre services : chacun ne lit que sa propre base." if fr else
                  "Django 6.1 · Django REST Framework · Simple JWT · Pika · Consul · Traefik. "
                  "No foreign key across services: each one reads only its own database.")},
        {"title": "Sécurité" if fr else "Security",
         "bullets": ([
             "auth-service signe les JWT avec sa clé privée RS256 ; elle ne quitte jamais sa machine.",
             "Les autres services récupèrent la clé publique au démarrage (via Consul) et vérifient les jetons localement.",
             "Rôles PATIENT, DOCTOR, ADMIN : groupes et permissions Django dans auth, claim « role » dans le jeton.",
             "401 = pas authentifié ; 403 = authentifié mais pas autorisé ; 404 sur les données d'un autre utilisateur.",
             "Interface : jetons dans la session Django, cookie HttpOnly, protection CSRF sur tous les formulaires.",
         ] if fr else [
             "auth-service signs the JWTs with its RS256 private key; the key never leaves its machine.",
             "The other services fetch the public key at startup (through Consul) and verify tokens locally.",
             "Roles PATIENT, DOCTOR, ADMIN: Django groups and permissions in auth, a 'role' claim in the token.",
             "401 = not authenticated; 403 = authenticated but not allowed; 404 on another user's data.",
             "UI: tokens in the Django session, HttpOnly cookie, CSRF protection on every form.",
         ])},
        {"title": "Réservation et double réservation" if fr else "Booking and double booking",
         "image": diagram("seq_booking.png", lang),
         "note": ("Garantie dans la base : contrainte unique partielle (médecin, début) pour les rendez-vous actifs. "
                  "Test : 10 réservations simultanées du même créneau → 1 réussite (201), 9 refus (409)." if fr else
                  "The guarantee is in the database: a partial unique constraint (doctor, start) on active appointments. "
                  "Test: 10 simultaneous bookings of one slot → 1 success (201), 9 refusals (409).")},
        {"title": "Communication asynchrone (RabbitMQ)" if fr else "Asynchronous communication (RabbitMQ)",
         "image": diagram("seq_async.png", lang),
         "note": ("Exchange topic, file durable, messages persistants, prefetch 1, ack manuel, consommateur idempotent. "
                  "Outbox : si RabbitMQ est arrêté, la réservation réussit et l'événement est publié plus tard." if fr else
                  "Topic exchange, durable queue, persistent messages, prefetch 1, manual ack, idempotent consumer. "
                  "Outbox: if RabbitMQ is down, the booking still succeeds and the event is published later.")},
        {"title": "Découverte de services et reverse proxy" if fr else "Service discovery and reverse proxy",
         "bullets": ([
             "Consul : chaque service s'enregistre au démarrage avec l'IP de sa machine et un health check /health/.",
             "Découverte côté serveur : Traefik lit les routes dans Consul (tags), sans redémarrage.",
             "Découverte côté client : booking demande à Consul une instance saine de directory et l'appelle directement.",
             "Répartition de charge : deux instances de directory, round robin ; une instance arrêtée est retirée automatiquement.",
         ] if fr else [
             "Consul: each service registers at startup with its machine's IP and a /health/ check.",
             "Server-side discovery: Traefik reads its routes from Consul (tags), with no restart.",
             "Client-side discovery: booking asks Consul for a healthy directory instance and calls it directly.",
             "Load balancing: two directory instances, round robin; a stopped instance is removed automatically.",
         ]),
         "image": IMG / "infra-traefik-directory-lb.png", "image_side": True},
        {"title": "Déploiement multi-serveurs" if fr else "Multi-server deployment",
         "image": diagram("deployment.png", lang),
         "note": ("Six portables sur le même réseau : L1 pour Consul, RabbitMQ et Traefik (Docker), "
                  "puis un service par portable, tous sous Windows." if fr else
                  "Six laptops on one network: L1 for Consul, RabbitMQ and Traefik (Docker), "
                  "then one service per laptop, all on Windows.")},
        {"title": "Tests et résultats" if fr else "Tests and results",
         "bullets": ([
             "96 tests Django (auth 21, directory 21, booking 18, notification 12, ui 24).",
             "Test de bout en bout à travers Traefik : 15 vérifications, 15 réussies (Fedora, puis Windows).",
             "Inscription, connexion, 401/403, recherche, créneaux, réservation, 409, concurrence, notifications, annulation, répartition de charge, Consul.",
             "Résilience vérifiée : worker arrêté, RabbitMQ arrêté, une instance de directory arrêtée.",
         ] if fr else [
             "96 Django tests (auth 21, directory 21, booking 18, notification 12, ui 24).",
             "End-to-end test through Traefik: 15 checks, 15 passed (on Fedora, then on Windows).",
             "Register, login, 401/403, search, slots, booking, 409, concurrency, notifications, cancellation, load balancing, Consul.",
             "Resilience checked: worker stopped, RabbitMQ stopped, one directory instance stopped.",
         ])},
        {"title": "Démonstration en direct" if fr else "Live demo",
         "bullets": ([
             "Consul et Traefik : cinq services, chacun sur son portable.",
             "Un patient réserve ; la notification arrive par RabbitMQ.",
             "Deux patients sur le même créneau : un seul gagne.",
             "Le médecin annule avec un motif ; le patient est notifié.",
             "On arrête le worker : la réservation marche, le message attend dans la file.",
             "On arrête une instance de directory : la recherche continue.",
             "Tous les tests en direct : 15/15, 5 machines distinctes.",
         ] if fr else [
             "Consul and Traefik: five services, each on its own laptop.",
             "A patient books; the notification arrives through RabbitMQ.",
             "Two patients on the same slot: only one wins.",
             "The doctor cancels with a reason; the patient is notified.",
             "We stop the worker: booking still works, the message waits in the queue.",
             "We stop a directory instance: search keeps working.",
             "All tests live: 15/15, 5 distinct machines.",
         ])},
        {"title": "Limites et perspectives" if fr else "Limits and perspectives",
         "bullets": ([
             "HTTP sur le réseau local (HTTPS avec Traefik et Let's Encrypt en production).",
             "Un seul serveur Consul ; un cluster de 3 serveurs tolérerait une panne (quorum Raft).",
             "SQLite par service ; PostgreSQL par service en production.",
             "Pas de révocation des refresh tokens ; pas d'ACL Consul.",
             "Perspectives : supervision (Prometheus, Grafana), journaux centralisés, conteneurs sur chaque machine.",
         ] if fr else [
             "HTTP on the local network (HTTPS with Traefik and Let's Encrypt in production).",
             "A single Consul server; a 3-server cluster would tolerate one failure (Raft quorum).",
             "SQLite per service; PostgreSQL per service in production.",
             "No refresh-token revocation; no Consul ACLs.",
             "Next: monitoring (Prometheus, Grafana), centralised logs, containers on every machine.",
         ])},
        {"kind": "title", "title": "Merci" if fr else "Thank you",
         "sub": "Questions ?" if fr else "Questions?",
         "foot": "github.com/Bazoun-Abderraouf/sehatii-wams"},
    ]


def text_box(slide, x, y, w, h, text, size, color=DARK, bold=False, align=PP_ALIGN.LEFT):
    box = slide.shapes.add_textbox(x, y, w, h)
    tf = box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.size, run.font.bold, run.font.color.rgb, run.font.name = Pt(size), bold, color, FONT
    return box


def picture(slide, path, x, y, w, h):
    iw, ih = Image.open(path).size
    scale = min(w / iw, h / ih)
    pw, ph = int(iw * scale), int(ih * scale)
    slide.shapes.add_picture(str(path), x + (w - pw) // 2, y + (h - ph) // 2, pw, ph)


def bullets(slide, x, y, w, h, items, size=20):
    box = slide.shapes.add_textbox(x, y, w, h)
    tf = box.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(10)
        run = p.add_run()
        run.text = "•  " + item
        run.font.size, run.font.color.rgb, run.font.name = Pt(size), DARK, FONT


def header(slide, title, number):
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(0.25), H)
    bar.fill.solid()
    bar.fill.fore_color.rgb = TEAL
    bar.line.fill.background()
    text_box(slide, Inches(0.6), Inches(0.35), Inches(11.5), Inches(0.9), title, 32, TEAL, bold=True)
    text_box(slide, Inches(12.3), Inches(7.0), Inches(0.8), Inches(0.4), str(number), 12, GREY, align=PP_ALIGN.RIGHT)
    text_box(slide, Inches(0.6), Inches(7.0), Inches(6), Inches(0.4), "Sehatii · WAMS", 12, GREY)


def two_pc(slides, lang):
    """The two-PC version of the deck: PC1 runs the infrastructure, auth and the interface; PC2 the rest."""
    fr = lang == "fr"
    for s in slides:
        if s.get("image") == diagram("deployment.png", lang):
            s["title"] = "Déploiement sur deux machines" if fr else "Deployment on two machines"
            s["image"] = diagram("deployment_2pc.png", lang)
            s["note"] = ("PC1 : Consul, RabbitMQ et Traefik (Docker), auth et l'interface. PC2 : directory et sa réplique, "
                         "booking, notification et son worker. Chaque réservation traverse le réseau." if fr else
                         "PC1: Consul, RabbitMQ and Traefik (Docker), auth and the interface. PC2: directory and its replica, "
                         "booking, notification and its worker. Every booking crosses the network.")
        if s.get("bullets") and s["title"] in ("Démonstration en direct", "Live demo"):
            b = list(s["bullets"])
            b[0] = ("Consul et Traefik : les services répartis sur deux machines." if fr else
                    "Consul and Traefik: the services spread over two machines.")
            b[-1] = ("Tous les tests en direct : 15/15, 2 machines distinctes." if fr else
                     "All tests live: 15/15, 2 distinct machines.")
            s["bullets"] = b
    return slides


def build(lang, variant=""):
    prs = Presentation()
    prs.slide_width, prs.slide_height = W, H
    blank = prs.slide_layouts[6]
    slides = content(lang)
    if variant == "2pc":
        slides = two_pc(slides, lang)
    for n, s in enumerate(slides, 1):
        slide = prs.slides.add_slide(blank)
        if s.get("kind") == "title":
            bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, W, H)
            bg.fill.solid()
            bg.fill.fore_color.rgb = TEAL
            bg.line.fill.background()
            text_box(slide, Inches(0.9), Inches(2.2), Inches(11.5), Inches(1.3), s["title"], 44, WHITE, bold=True)
            text_box(slide, Inches(0.9), Inches(3.5), Inches(11.5), Inches(0.8), s["sub"], 26, LIGHT)
            text_box(slide, Inches(0.9), Inches(5.6), Inches(11.5), Inches(0.5), s["foot"], 16, WHITE)
            if n == 1:
                text_box(slide, Inches(0.9), Inches(6.2), Inches(11.5), Inches(0.5), TEAM, 14, LIGHT)
            continue
        header(slide, s["title"], n)
        top, left, width = Inches(1.4), Inches(0.6), Inches(12.2)
        bottom = Inches(6.85)
        note_h = Inches(0.95) if s.get("note") else 0
        if s.get("table"):
            rows, cols = len(s["table"]), len(s["table"][0])
            shape = slide.shapes.add_table(rows, cols, left, top, width, Inches(0.55) * rows)
            table = shape.table
            for c, wdt in enumerate((3.4, 7.2, 1.6)):
                table.columns[c].width = Inches(wdt)
            for r, row in enumerate(s["table"]):
                for c, val in enumerate(row):
                    cell = table.cell(r, c)
                    cell.text = val
                    para = cell.text_frame.paragraphs[0]
                    para.runs[0].font.size, para.runs[0].font.name = Pt(18), FONT
                    para.runs[0].font.bold = r == 0
                    cell.fill.solid()
                    cell.fill.fore_color.rgb = TEAL if r == 0 else (LIGHT if r % 2 else WHITE)
                    para.runs[0].font.color.rgb = WHITE if r == 0 else DARK
        elif s.get("image") and s.get("bullets"):
            bullets(slide, left, top, Inches(6.6), bottom - top, s["bullets"], 19)
            picture(slide, s["image"], Inches(7.4), top, Inches(5.5), bottom - top)
        elif s.get("image"):
            picture(slide, s["image"], left, top, width, bottom - top - note_h)
        elif s.get("bullets"):
            bullets(slide, left, top, width, bottom - top, s["bullets"], 22)
        if s.get("note"):
            text_box(slide, left, bottom - note_h + Inches(0.1), width, note_h, s["note"], 16, GREY)
    out = HERE / (f"presentation_2pc_{lang}.pptx" if variant == "2pc" else f"presentation_{lang}.pptx")
    cp = prs.core_properties
    cp.author = "Sehatii team"
    cp.last_modified_by = "Sehatii team"
    cp.title = "Sehatii WAMS"
    cp.comments = ""
    cp.revision = 1
    prs.save(out)
    print("wrote", out)


if __name__ == "__main__":
    for language in ("fr", "en"):
        build(language)
        build(language, "2pc")
