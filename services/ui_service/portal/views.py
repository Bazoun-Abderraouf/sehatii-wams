"""The pages of the web application. Every piece of data comes from the APIs."""
import socket
from datetime import date, datetime, timedelta
from urllib.parse import urlparse

import requests
from django.conf import settings
from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme, urlencode
from django.views.decorators.http import require_POST

from . import api_client as api
from .decorators import login_required_session, role_required
from .forms import (
    AvailabilityForm,
    CancelForm,
    DirectoryProfileForm,
    DoctorCreateForm,
    DoctorProfileForm,
    LoginForm,
    RegisterForm,
    SlotLengthForm,
)

HOME_BY_ROLE = {"PATIENT": "my_appointments", "DOCTOR": "agenda", "ADMIN": "admin_doctors"}


def _page(request):
    try:
        return max(1, int(request.GET.get("page", 1)))
    except ValueError:
        return 1


def _pagination(body, page):
    count = body.get("count", 0)
    pages = max(1, -(-count // 10))
    return {"page": page, "pages": pages, "count": count,
            "has_next": bool(body.get("next")), "has_previous": bool(body.get("previous"))}


def _reference(request):
    specialties = api.data(api.get(request, "/api/directory/specialties/", auth=False)) or []
    wilayas = api.data(api.get(request, "/api/directory/wilayas/", auth=False)) or []
    return specialties, wilayas


def _safe_next(request, default):
    target = request.POST.get("next") or request.GET.get("next")
    if target and url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}):
        return target
    return default


def _parse_day(value):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return timezone.localdate()


# --- public pages ------------------------------------------------------------

def home(request):
    specialties, wilayas = _reference(request)
    page = _page(request)
    params = {k: request.GET[k] for k in ("specialty", "wilaya", "q") if request.GET.get(k)}
    r = api.get(request, "/api/directory/doctors/", params={**params, "page": page}, auth=False)
    body = api.data(r) if r.status_code == 200 else {}
    return render(request, "portal/home.html", {
        "specialties": specialties, "wilayas": wilayas, "doctors": body.get("results", []),
        "pagination": _pagination(body, page), "filters": params, "query": urlencode(params),
        "searched": bool(params),
    })


def doctor_detail(request, doctor_id):
    r = api.get(request, f"/api/directory/doctors/{doctor_id}/", auth=False)
    if r.status_code == 404:
        raise Http404("Médecin introuvable")
    doctor = api.data(r)
    # The Algerian week starts on Sunday (weekday 6 in Python's numbering).
    doctor["availabilities"] = sorted(doctor.get("availabilities", []), key=lambda a: ((a["weekday"] + 1) % 7, a["start_time"]))
    day = _parse_day(request.GET.get("date"))
    slots, slot_error = [], None
    s = api.get(request, f"/api/booking/doctors/{doctor_id}/slots/", params={"date": day.isoformat()}, auth=False)
    if s.status_code == 200:
        slots = api.data(s).get("slots", [])
    else:
        slot_error = api.error_text(s, "Impossible de charger les créneaux.")
    today = timezone.localdate()
    return render(request, "portal/doctor_detail.html", {
        "doctor": doctor, "day": day, "slots": slots, "slot_error": slot_error,
        "previous_day": day - timedelta(days=1) if day > today else None, "next_day": day + timedelta(days=1),
        "today": today, "max_day": today + timedelta(days=60),
    })


def book(request, doctor_id):
    start = request.POST.get("start_at") or request.GET.get("start", "")
    if not request.session.get("access"):
        return redirect(f"{reverse('login')}?{urlencode({'next': request.get_full_path()})}")
    if request.session.get("role") != "PATIENT":
        messages.error(request, "Seul un compte patient peut réserver un rendez-vous.")
        return redirect("doctor_detail", doctor_id=doctor_id)
    try:
        start_dt = timezone.localtime(datetime.fromisoformat(start))
    except ValueError:
        messages.error(request, "Créneau invalide.")
        return redirect("doctor_detail", doctor_id=doctor_id)
    back = f"{reverse('doctor_detail', args=[doctor_id])}?date={start_dt.date().isoformat()}"
    if request.method == "POST":
        r = api.post(request, "/api/booking/appointments/", {"doctor_id": doctor_id, "start_at": start})
        if r.status_code == 201:
            messages.success(request, "Rendez-vous confirmé. Vous recevrez une notification.")
            return redirect("my_appointments")
        if r.status_code == 409:
            messages.error(request, "Ce créneau vient d'être réservé. Choisissez-en un autre.")
        else:
            messages.error(request, api.error_text(r, "La réservation a échoué."))
        return redirect(back)
    r = api.get(request, f"/api/directory/doctors/{doctor_id}/", auth=False)
    if r.status_code == 404:
        raise Http404("Médecin introuvable")
    return render(request, "portal/book_confirm.html", {
        "doctor": api.data(r), "start": start, "start_dt": start_dt, "back": back,
    })


# --- authentication ----------------------------------------------------------

def login_view(request):
    form = LoginForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        r = api.post(request, "/api/auth/token/", {
            "email": form.cleaned_data["email"], "password": form.cleaned_data["password"],
        }, auth=False)
        if r.status_code == 200:
            tokens = api.data(r)
            request.session.cycle_key()
            api.store_tokens(request, tokens["access"], tokens["refresh"])
            messages.success(request, f"Bienvenue {request.session['full_name']}.")
            default = reverse(HOME_BY_ROLE.get(request.session["role"], "home"))
            return redirect(_safe_next(request, default))
        form.add_error(None, "Email ou mot de passe incorrect, ou compte désactivé.")
    return render(request, "portal/login.html", {"form": form, "next": request.GET.get("next", "")})


def register_view(request):
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        payload = {k: form.cleaned_data[k] for k in ("full_name", "email", "phone", "password")}
        r = api.post(request, "/api/auth/register/", payload, auth=False)
        if r.status_code == 201:
            t = api.post(request, "/api/auth/token/", {"email": payload["email"], "password": payload["password"]}, auth=False)
            if t.status_code == 200:
                tokens = api.data(t)
                request.session.cycle_key()
                api.store_tokens(request, tokens["access"], tokens["refresh"])
            messages.success(request, "Compte créé. Vous êtes connecté.")
            return redirect(_safe_next(request, reverse("home")))
        body = api.data(r)
        for field, errors in (body.items() if isinstance(body, dict) else []):
            target = field if field in form.fields else None
            form.add_error(target, " ".join(errors) if isinstance(errors, list) else str(errors))
    return render(request, "portal/register.html", {"form": form, "next": request.GET.get("next", "")})


@require_POST
def logout_view(request):
    request.session.flush()
    messages.info(request, "Vous êtes déconnecté.")
    return redirect("home")


# --- patient -----------------------------------------------------------------

def _all_pages(request, path, params=None, limit=10):
    items = []
    for page in range(1, limit + 1):
        r = api.get(request, path, params={**(params or {}), "page": page})
        if r.status_code != 200:
            break
        body = api.data(r)
        items.extend(body.get("results", []))
        if not body.get("next"):
            break
    return items


@role_required("PATIENT")
def my_appointments(request):
    items = _all_pages(request, "/api/booking/appointments/")
    now = timezone.now()
    upcoming = [a for a in items if datetime.fromisoformat(a["start_at"]) >= now]
    past = [a for a in items if datetime.fromisoformat(a["start_at"]) < now][::-1]
    return render(request, "portal/my_appointments.html", {"upcoming": upcoming, "past": past})


@require_POST
@role_required("PATIENT", "DOCTOR", "ADMIN")
def cancel_appointment(request, appointment_id):
    form = CancelForm(request.POST)
    reason = form.data.get("reason", "").strip()
    r = api.post(request, f"/api/booking/appointments/{appointment_id}/cancel/", {"reason": reason})
    if r.status_code == 200:
        messages.success(request, "Rendez-vous annulé.")
    else:
        messages.error(request, api.error_text(r, "Annulation impossible."))
    role = request.session.get("role")
    default = reverse({"PATIENT": "my_appointments", "DOCTOR": "agenda", "ADMIN": "admin_appointments"}[role])
    return redirect(_safe_next(request, default))


# --- doctor ------------------------------------------------------------------

@role_required("DOCTOR")
def agenda(request):
    day = _parse_day(request.GET.get("date"))
    items = _all_pages(request, "/api/booking/appointments/", {"date": day.isoformat()})
    return render(request, "portal/agenda.html", {
        "day": day, "appointments": items,
        "previous_day": day - timedelta(days=1), "next_day": day + timedelta(days=1),
        "today": timezone.localdate(),
    })


def _my_profile(request):
    r = api.get(request, "/api/directory/doctors/me/")
    if r.status_code == 404:
        return None
    return api.data(r)


@role_required("DOCTOR")
def availability(request):
    form, slot_form = AvailabilityForm(), None
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "add":
            form = AvailabilityForm(request.POST)
            if form.is_valid():
                payload = {
                    "weekday": form.cleaned_data["weekday"],
                    "start_time": form.cleaned_data["start_time"].strftime("%H:%M"),
                    "end_time": form.cleaned_data["end_time"].strftime("%H:%M"),
                }
                r = api.post(request, "/api/directory/availability/", payload)
                if r.status_code == 201:
                    messages.success(request, "Disponibilité ajoutée.")
                    return redirect("availability")
                messages.error(request, api.error_text(r))
        elif action == "delete":
            r = api.delete(request, f"/api/directory/availability/{int(request.POST.get('id', 0))}/")
            if r.status_code == 204:
                messages.success(request, "Disponibilité supprimée.")
            else:
                messages.error(request, api.error_text(r))
            return redirect("availability")
        elif action == "slot":
            slot_form = SlotLengthForm(request.POST)
            if slot_form.is_valid():
                r = api.patch(request, "/api/directory/doctors/me/", {"slot_minutes": slot_form.cleaned_data["slot_minutes"]})
                if r.status_code == 200:
                    messages.success(request, "Durée des créneaux mise à jour.")
                    return redirect("availability")
                messages.error(request, api.error_text(r))
    profile = _my_profile(request)
    if profile is None:
        messages.error(request, "Aucun profil médecin n'est associé à ce compte. Contactez l'administrateur.")
        return render(request, "portal/availability.html", {"profile": None})
    profile["availabilities"] = sorted(profile["availabilities"], key=lambda a: ((a["weekday"] + 1) % 7, a["start_time"]))
    slot_form = slot_form or SlotLengthForm(initial={"slot_minutes": profile["slot_minutes"]})
    return render(request, "portal/availability.html", {"profile": profile, "form": form, "slot_form": slot_form})


@role_required("DOCTOR")
def doctor_profile(request):
    profile = _my_profile(request)
    if profile is None:
        messages.error(request, "Aucun profil médecin n'est associé à ce compte. Contactez l'administrateur.")
        return render(request, "portal/doctor_profile.html", {"profile": None})
    form = DoctorProfileForm(request.POST or None, initial=profile)
    if request.method == "POST" and form.is_valid():
        payload = {**form.cleaned_data, "consultation_fee_dzd": str(form.cleaned_data["consultation_fee_dzd"])}
        r = api.patch(request, "/api/directory/doctors/me/", payload)
        if r.status_code == 200:
            messages.success(request, "Profil mis à jour.")
            return redirect("doctor_profile")
        messages.error(request, api.error_text(r))
    return render(request, "portal/doctor_profile.html", {"profile": profile, "form": form})


# --- notifications -----------------------------------------------------------

@login_required_session
def notifications(request):
    if request.method == "POST":
        if request.POST.get("action") == "read-all":
            api.post(request, "/api/notifications/notifications/read-all/")
        elif request.POST.get("id"):
            api.post(request, f"/api/notifications/notifications/{int(request.POST['id'])}/read/")
        return redirect(f"{reverse('notifications')}?page={_page(request)}")
    page = _page(request)
    r = api.get(request, "/api/notifications/notifications/", params={"page": page})
    body = api.data(r) if r.status_code == 200 else {}
    return render(request, "portal/notifications.html", {
        "items": body.get("results", []), "pagination": _pagination(body, page),
    })


# --- admin -------------------------------------------------------------------

def _create_directory_profile(request, account_id, full_name, phone, cleaned):
    return api.post(request, "/api/directory/doctors/", {
        "account_id": account_id, "full_name": full_name, "phone": phone or "",
        "specialty": cleaned["specialty"], "wilaya": cleaned["wilaya"], "address": cleaned.get("address", ""),
        "consultation_fee_dzd": str(cleaned["consultation_fee_dzd"]), "slot_minutes": cleaned["slot_minutes"],
    })


@role_required("ADMIN")
def admin_doctors(request):
    specialties, wilayas = _reference(request)
    form = DoctorCreateForm(request.POST or None, specialties=specialties, wilayas=wilayas)
    if request.method == "POST" and form.is_valid():
        c = form.cleaned_data
        # Step 1: the auth account, role DOCTOR.
        r = api.post(request, "/api/auth/accounts/", {
            "email": c["email"], "full_name": c["full_name"], "phone": c["phone"], "password": c["password"],
            "role": "DOCTOR",
        })
        if r.status_code != 201:
            messages.error(request, "Compte non créé : " + api.error_text(r))
        else:
            account = api.data(r)
            # Step 2: the directory profile, linked by account_id.
            p = _create_directory_profile(request, account["id"], c["full_name"], c["phone"], c)
            if p.status_code == 201:
                messages.success(request, f"Médecin {c['full_name']} créé.")
                return redirect("admin_doctors")
            messages.error(request, "Le compte a été créé mais pas le profil : " + api.error_text(p))
            return redirect("admin_doctor_profile", account_id=account["id"])
    page = _page(request)
    r = api.get(request, "/api/directory/doctors/", params={"all": "1", "page": page})
    body = api.data(r) if r.status_code == 200 else {}
    return render(request, "portal/admin_doctors.html", {
        "form": form, "doctors": body.get("results", []), "pagination": _pagination(body, page),
    })


@role_required("ADMIN")
def admin_doctor_profile(request, account_id):
    """Create the directory profile for an existing DOCTOR account (step 2 retry)."""
    a = api.get(request, f"/api/auth/accounts/{account_id}/")
    if a.status_code != 200:
        raise Http404("Compte introuvable")
    account = api.data(a)
    specialties, wilayas = _reference(request)
    form = DirectoryProfileForm(request.POST or None, specialties=specialties, wilayas=wilayas)
    if request.method == "POST" and form.is_valid():
        p = _create_directory_profile(request, account["id"], account["full_name"], account.get("phone"), form.cleaned_data)
        if p.status_code == 201:
            messages.success(request, "Profil créé.")
            return redirect("admin_doctors")
        messages.error(request, api.error_text(p))
    return render(request, "portal/admin_doctor_profile.html", {"account": account, "form": form})


@require_POST
@role_required("ADMIN")
def admin_doctor_status(request, doctor_id):
    active = request.POST.get("is_active") == "1"
    r = api.patch(request, f"/api/directory/doctors/{doctor_id}/", {"is_active": active})
    if r.status_code != 200:
        messages.error(request, api.error_text(r))
        return redirect("admin_doctors")
    account_id = api.data(r).get("account_id")
    a = api.patch(request, f"/api/auth/accounts/{account_id}/", {"is_active": active})
    if a.status_code == 200:
        messages.success(request, "Médecin réactivé." if active else "Médecin désactivé (profil masqué et connexion bloquée).")
    else:
        messages.warning(request, "Profil mis à jour, mais pas le compte : " + api.error_text(a))
    return redirect(_safe_next(request, reverse("admin_doctors")))


@role_required("ADMIN")
def admin_appointments(request):
    page = _page(request)
    params = {"page": page}
    if request.GET.get("status"):
        params["status"] = request.GET["status"]
    r = api.get(request, "/api/booking/appointments/", params=params)
    body = api.data(r) if r.status_code == 200 else {}
    return render(request, "portal/admin_appointments.html", {
        "appointments": body.get("results", []), "pagination": _pagination(body, page),
        "status": request.GET.get("status", ""),
    })


def _tcp_ok(address, timeout=2):
    host, _, port = address.rpartition(":")
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True
    except (OSError, ValueError):
        return False


@role_required("ADMIN")
def system_status(request):
    """Live view of the registry: every service, its instances and their health."""
    consul = settings.CONSUL_URL.rstrip("/")
    services, leader, consul_ok = [], None, True
    try:
        leader = requests.get(f"{consul}/v1/status/leader", timeout=3).json()
        names = sorted(requests.get(f"{consul}/v1/catalog/services", timeout=3).json().keys())
        for name in names:
            if name == "consul":
                continue
            entries = requests.get(f"{consul}/v1/health/service/{name}", timeout=3).json()
            instances = []
            for e in entries:
                checks = e.get("Checks", [])
                worst = "passing"
                for c in checks:
                    if c["Status"] == "critical" or (c["Status"] == "warning" and worst == "passing"):
                        worst = c["Status"]
                svc = e["Service"]
                instances.append({
                    "id": svc["ID"], "address": svc.get("Address") or e["Node"]["Address"], "port": svc["Port"],
                    "node": e["Node"]["Node"], "status": worst,
                })
            services.append({"name": name, "instances": instances})
    except (requests.RequestException, ValueError, KeyError):
        consul_ok = False
    return render(request, "portal/system.html", {
        "services": services, "consul_ok": consul_ok, "consul_url": consul, "leader": leader,
        "rabbitmq_addr": settings.RABBITMQ_ADDR, "rabbitmq_ok": _tcp_ok(settings.RABBITMQ_ADDR),
        "gateway": settings.GATEWAY_URL, "consul_host": urlparse(consul).hostname,
    })
