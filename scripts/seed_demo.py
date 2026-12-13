#!/usr/bin/env python3
"""Create the demo data through the gateway, as the admin. Idempotent.

  python scripts/seed_demo.py --gateway http://<infra-ip> --admin-email <e> --admin-password <p>

8 doctors (auth account + directory profile + weekly availability:
Sunday to Thursday, 09:00-12:00 and 13:30-16:30), and 3 patients.
"""
import argparse
import sys
from urllib.parse import urlparse

import requests

DOCTOR_PASSWORD = "Docteur2026"
PATIENT_PASSWORD = "Patient2026"

# Python weekdays: 0 = Monday ... 6 = Sunday. The Algerian working week is Sunday to Thursday.
WORKING_DAYS = [6, 0, 1, 2, 3]
WINDOWS = [("09:00", "12:00"), ("13:30", "16:30")]

DOCTORS = [
    # email name, full name, specialty, wilaya, address, fee, slot minutes
    ("amine.benali", "Amine Benali", "cardiologie", 16, "12 rue Didouche Mourad, Alger-Centre", 3000, 30),
    ("sara.khelifi", "Sara Khelifi", "pediatrie", 35, "Cité des 1200 logements, Boumerdès", 2000, 30),
    ("karim.haddad", "Karim Haddad", "medecine-generale", 35, "Rue de l'Indépendance, Boudouaou", 1500, 20),
    ("nadia.amrani", "Nadia Amrani", "dermatologie", 31, "Boulevard de la Soummam, Oran", 2500, 30),
    ("yacine.mebarki", "Yacine Mebarki", "ophtalmologie", 15, "Avenue Abane Ramdane, Tizi Ouzou", 2500, 30),
    ("lina.bouzid", "Lina Bouzid", "gynecologie", 16, "Lotissement Ben Omar, Kouba", 3000, 30),
    ("rachid.saidi", "Rachid Saïdi", "orl", 31, "Rue Larbi Ben M'hidi, Oran", 2000, 30),
    ("meriem.ait-ali", "Meriem Aït Ali", "dentisterie", 15, "Nouvelle ville, Tizi Ouzou", 2000, 30),
]
PATIENTS = [
    ("patient1@sehatii.demo", "Yasmine Belkacem", "0550000001"),
    ("patient2@sehatii.demo", "Mohamed Cherif", "0550000002"),
    ("patient3@sehatii.demo", "Amel Ziani", "0550000003"),
]


DIRECT_PORTS = {"/api/auth": 8001, "/api/directory": 8002}


class Api:
    def __init__(self, gateway, direct=False):
        self.base = gateway.rstrip("/")
        self.direct = direct
        self.session = requests.Session()

    def url(self, path):
        if self.direct:  # no Traefik: call the service's own port (testing only)
            host = urlparse(self.base).hostname or "localhost"
            for prefix, port in DIRECT_PORTS.items():
                if path.startswith(prefix):
                    return f"http://{host}:{port}{path}"
        return self.base + path

    def call(self, method, path, token=None, **kwargs):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        return self.session.request(method, self.url(path), headers=headers, timeout=10, **kwargs)

    def token(self, email, password):
        r = self.call("POST", "/api/auth/token/", json={"email": email, "password": password})
        if r.status_code != 200:
            return None
        return r.json()["access"]


def find_account(api, admin, email):
    page = 1
    while True:
        r = api.call("GET", "/api/auth/accounts/", admin, params={"page": page})
        r.raise_for_status()
        body = r.json()
        for account in body["results"]:
            if account["email"] == email:
                return account
        if not body.get("next"):
            return None
        page += 1


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--gateway", default="http://localhost")
    parser.add_argument("--admin-email", required=True)
    parser.add_argument("--admin-password", required=True)
    parser.add_argument("--direct", action="store_true", help="call auth/directory on ports 8001/8002, no Traefik")
    args = parser.parse_args()

    api = Api(args.gateway, args.direct)
    admin = api.token(args.admin_email, args.admin_password)
    if not admin:
        sys.exit("Admin login failed: check --admin-email / --admin-password and that auth-service is up.")

    rows = []
    for key, full_name, specialty, wilaya, address, fee, slot in DOCTORS:
        email = f"dr.{key}@sehatii.demo"
        account = find_account(api, admin, email)
        if account is None:
            r = api.call("POST", "/api/auth/accounts/", admin, json={
                "email": email, "full_name": full_name, "password": DOCTOR_PASSWORD, "role": "DOCTOR",
                "phone": "0661000000",
            })
            r.raise_for_status()
            account = r.json()
            status = "created"
        else:
            status = "exists"
        r = api.call("GET", f"/api/directory/doctors/by-account/{account['id']}/", admin)
        if r.status_code == 404:
            r = api.call("POST", "/api/directory/doctors/", admin, json={
                "account_id": account["id"], "full_name": full_name, "specialty": specialty, "wilaya": wilaya,
                "address": address, "phone": "0661000000", "consultation_fee_dzd": str(fee), "slot_minutes": slot,
                "bio": f"Consultations au cabinet, sur rendez-vous. Tarif {fee} DZD.",
            })
            if r.status_code != 201:
                sys.exit(f"profile for {email} failed: {r.status_code} {r.text}")
        profile = r.json()
        if not profile.get("availabilities"):
            doctor_token = api.token(email, DOCTOR_PASSWORD)
            for day in WORKING_DAYS:
                for start, end in WINDOWS:
                    r = api.call("POST", "/api/directory/availability/", doctor_token,
                                 json={"weekday": day, "start_time": start, "end_time": end})
                    if r.status_code != 201:
                        sys.exit(f"availability for {email} failed: {r.status_code} {r.text}")
        rows.append(("DOCTOR", email, DOCTOR_PASSWORD, f"Dr {full_name}", profile.get("specialty_name", specialty),
                     profile.get("wilaya_name", wilaya), status))

    for email, full_name, phone in PATIENTS:
        r = api.call("POST", "/api/auth/register/", json={
            "email": email, "full_name": full_name, "phone": phone, "password": PATIENT_PASSWORD,
        })
        status = "created" if r.status_code == 201 else "exists"
        rows.append(("PATIENT", email, PATIENT_PASSWORD, full_name, "", "", status))

    print()
    header = ("ROLE", "EMAIL", "PASSWORD", "NAME", "SPECIALTY", "WILAYA", "")
    widths = [max(len(str(r[i])) for r in rows + [header]) for i in range(len(header))]
    for row in [header] + rows:
        print("  ".join(str(v).ljust(w) for v, w in zip(row, widths)))
    print(f"\nSEED DONE: {sum(1 for r in rows if r[0] == 'DOCTOR')} doctors, {len(PATIENTS)} patients.")


if __name__ == "__main__":
    main()
