#!/usr/bin/env python3
"""End-to-end checks of the deployed platform, through Traefik.

  python scripts/smoke_test.py --gateway http://<infra-ip> --consul http://<infra-ip>:8500 \\
      --admin-email <e> --admin-password <p>

Run scripts/seed_demo.py first. Prints one line per check (PASS / FAIL / WARN)
and "SMOKE SUMMARY: <n> passed, <m> failed". Exit code 0 only if nothing failed.

--direct talks to the services on localhost:8000-8004 without Traefik (used
to test the code before any infrastructure exists).
"""
import argparse
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from urllib.parse import urlparse

import requests

DIRECT = {"/api/auth": 8001, "/api/directory": 8002, "/api/booking": 8003, "/api/notifications": 8004, "": 8000}
WORKING_DAYS = {6, 0, 1, 2, 3}  # Sunday..Thursday (Python weekday numbers)
SERVICES = ["auth", "directory", "booking", "notification", "ui"]


class Smoke:
    def __init__(self, args):
        self.args = args
        self.gateway = args.gateway.rstrip("/")
        self.passed = self.failed = self.warned = 0
        self.ctx = {}

    # -- HTTP helpers --------------------------------------------------------
    def url(self, path):
        if self.args.direct:
            for prefix, port in DIRECT.items():
                if path.startswith(prefix):
                    host = urlparse(self.gateway).hostname or "localhost"
                    return f"http://{host}:{port}{path}"
        return self.gateway + path

    def req(self, method, path, token=None, **kwargs):
        headers = kwargs.pop("headers", {})
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return requests.request(method, self.url(path), headers=headers, timeout=15, **kwargs)

    def register_and_login(self, label):
        email = f"smoke.{label}.{uuid.uuid4().hex[:8]}@sehatii.test"
        r = self.req("POST", "/api/auth/register/", json={
            "email": email, "full_name": f"Smoke {label}", "password": "smoke-pass-123"})
        if r.status_code != 201:
            raise AssertionError(f"register {r.status_code} {r.text[:200]}")
        t = self.req("POST", "/api/auth/token/", json={"email": email, "password": "smoke-pass-123"})
        if t.status_code != 200:
            raise AssertionError(f"login {t.status_code} {t.text[:200]}")
        return email, t.json()

    def wait_notification(self, token, appointment_id, kind, seconds=15):
        deadline = time.time() + seconds
        while time.time() < deadline:
            r = self.req("GET", "/api/notifications/notifications/", token)
            if r.status_code == 200:
                for n in r.json().get("results", []):
                    if n["appointment_id"] == appointment_id and n["kind"] == kind:
                        return n
            time.sleep(1)
        return None

    # -- reporting -------------------------------------------------------------
    def check(self, cid, description, fn):
        try:
            result = fn()
        except Exception as exc:  # any failure, including assertion errors and network errors
            self.failed += 1
            print(f"FAIL {cid} {description}: {exc}")
            return
        if isinstance(result, tuple) and result[0] == "WARN":
            self.warned += 1
            print(f"WARN {cid} {description}: {result[1]}")
            return
        self.passed += 1
        print(f"PASS {cid} {description}" + (f" ({result})" if result else ""))

    # -- the checks --------------------------------------------------------------
    def s01(self):
        r = self.req("GET", "/")
        assert r.status_code == 200 and "Sehatii" in r.text, f"status {r.status_code}"
        return r.headers.get("X-Sehatii-Instance", "")

    def s02(self):
        s = self.req("GET", "/api/directory/specialties/").json()
        w = self.req("GET", "/api/directory/wilayas/").json()
        assert len(s) >= 10, f"{len(s)} specialties"
        assert len(w) == 58, f"{len(w)} wilayas"
        return f"{len(s)} specialties, {len(w)} wilayas"

    def s03(self):
        email, tokens = self.register_and_login("patient")
        assert tokens.get("access") and tokens.get("refresh"), "missing tokens"
        me = self.req("GET", "/api/auth/me/", tokens["access"]).json()
        assert me["role"] == "PATIENT", me
        self.ctx["patient"] = tokens
        return email

    def s04(self):
        r = self.req("GET", "/api/booking/appointments/")
        assert r.status_code == 401, f"no token -> {r.status_code}"
        r = self.req("GET", "/api/auth/accounts/", self.ctx["patient"]["access"])
        assert r.status_code == 403, f"patient on accounts -> {r.status_code}"
        return "401 without token, 403 for a patient"

    def s05(self):
        r = self.req("GET", "/api/directory/doctors/", params={"q": "Benali"}).json()
        if not r["results"]:
            r = self.req("GET", "/api/directory/doctors/").json()
        assert r["results"], "no doctor found (run seed_demo.py first)"
        self.ctx["doctor"] = r["results"][0]
        return f"Dr {self.ctx['doctor']['full_name']}"

    def s06(self):
        doctor_id = self.ctx["doctor"]["id"]
        day = date.today() + timedelta(days=1)
        for _ in range(14):
            if day.weekday() in WORKING_DAYS:
                r = self.req("GET", f"/api/booking/doctors/{doctor_id}/slots/", params={"date": day.isoformat()})
                assert r.status_code == 200, f"{r.status_code} {r.text[:200]}"
                slots = r.json()["slots"]
                if len(slots) >= 2:
                    self.ctx["slots"] = slots
                    return f"{len(slots)} slots on {day}"
            day += timedelta(days=1)
        raise AssertionError("no working day with free slots in the next two weeks")

    def s07(self):
        body = {"doctor_id": self.ctx["doctor"]["id"], "start_at": self.ctx["slots"][0]}
        r = self.req("POST", "/api/booking/appointments/", self.ctx["patient"]["access"], json=body)
        assert r.status_code == 201, f"first booking {r.status_code} {r.text[:200]}"
        self.ctx["appointment"] = r.json()
        r2 = self.req("POST", "/api/booking/appointments/", self.ctx["patient"]["access"], json=body)
        assert r2.status_code == 409 and r2.json().get("code") == "SLOT_TAKEN", f"second booking {r2.status_code} {r2.text[:200]}"
        return f"appointment #{self.ctx['appointment']['id']}"

    def s08(self):
        tokens = [self.register_and_login(f"race{i}")[1]["access"] for i in range(10)]
        self.ctx["other_patient"] = tokens[0]
        body = {"doctor_id": self.ctx["doctor"]["id"], "start_at": self.ctx["slots"][1]}
        with ThreadPoolExecutor(max_workers=10) as pool:
            codes = list(pool.map(
                lambda t: self.req("POST", "/api/booking/appointments/", t, json=body).status_code, tokens))
        summary = {c: codes.count(c) for c in sorted(set(codes))}
        assert codes.count(201) == 1 and codes.count(409) == 9, f"status codes {summary}"
        assert not any(c >= 500 for c in codes), f"server errors {summary}"
        return f"status codes {summary}"

    def s09(self):
        n = self.wait_notification(self.ctx["patient"]["access"], self.ctx["appointment"]["id"], "APPOINTMENT_BOOKED")
        assert n, "no notification after 15 s (is the notification worker running?)"
        return n["body"]

    def s10(self):
        t = self.req("POST", "/api/auth/token/", json={"email": self.args.doctor_email, "password": self.args.doctor_password})
        assert t.status_code == 200, f"doctor login {t.status_code}"
        r = self.req("GET", "/api/booking/appointments/", t.json()["access"], params={"status": "BOOKED"})
        assert r.status_code == 200, r.status_code
        ids = [a["id"] for a in r.json()["results"]]
        page = 2
        while r.json().get("next") and self.ctx["appointment"]["id"] not in ids:
            r = self.req("GET", "/api/booking/appointments/", t.json()["access"], params={"status": "BOOKED", "page": page})
            ids += [a["id"] for a in r.json()["results"]]
            page += 1
        assert self.ctx["appointment"]["id"] in ids, "the doctor does not see the appointment"
        return self.args.doctor_email

    def s11(self):
        r = self.req("GET", f"/api/booking/appointments/{self.ctx['appointment']['id']}/", self.ctx["other_patient"])
        assert r.status_code == 404, f"{r.status_code}"

    def s12(self):
        path = f"/api/booking/appointments/{self.ctx['appointment']['id']}/cancel/"
        r = self.req("POST", path, self.ctx["patient"]["access"], json={"reason": ""})
        assert r.status_code == 200, f"cancel {r.status_code} {r.text[:200]}"
        r = self.req("POST", path, self.ctx["patient"]["access"], json={"reason": ""})
        assert r.status_code == 409, f"second cancel {r.status_code}"
        n = self.wait_notification(self.ctx["patient"]["access"], self.ctx["appointment"]["id"], "APPOINTMENT_CANCELLED")
        assert n, "no cancellation notification after 15 s"
        return n["body"]

    def s13(self):
        seen = []
        for _ in range(10):
            r = self.req("GET", "/api/directory/specialties/")
            seen.append(r.headers.get("X-Sehatii-Instance", "?"))
        distinct = sorted(set(seen))
        if len(distinct) < 2:
            return ("WARN", f"only one instance answered: {distinct}")
        return ", ".join(f"{i} x{seen.count(i)}" for i in distinct)

    def s14(self):
        r = self.req("POST", "/api/auth/token/refresh/", json={"refresh": self.ctx["patient"]["refresh"]})
        assert r.status_code == 200 and r.json().get("access"), f"{r.status_code}"
        me = self.req("GET", "/api/auth/me/", r.json()["access"])
        assert me.status_code == 200, f"/me with the new token: {me.status_code}"

    def s15(self):
        consul = self.args.consul or f"http://{urlparse(self.gateway).hostname}:8500"
        lines = []
        for name in SERVICES:
            entries = requests.get(f"{consul}/v1/health/service/{name}", timeout=5).json()
            assert entries, f"{name} is not registered"
            for e in entries:
                states = {c["Status"] for c in e["Checks"]}
                assert states == {"passing"}, f"{e['Service']['ID']} is {states}"
            lines.append(f"{name}:{len(entries)}")
        return " ".join(lines)

    def run(self):
        checks = [
            ("S01", "gateway reachable, UI page served", self.s01),
            ("S02", "reference data (specialties >= 10, 58 wilayas)", self.s02),
            ("S03", "register a patient, login, /me role PATIENT", self.s03),
            ("S04", "401 without token, 403 for the wrong role", self.s04),
            ("S05", "search finds a demo doctor", self.s05),
            ("S06", "free slots on the next working day", self.s06),
            ("S07", "book a slot 201, same slot again 409 SLOT_TAKEN", self.s07),
            ("S08", "10 parallel bookings of one slot: one 201, nine 409", self.s08),
            ("S09", "booking notification via RabbitMQ within 15 s", self.s09),
            ("S10", "the doctor sees the appointment", self.s10),
            ("S11", "another patient gets 404 on it", self.s11),
            ("S12", "patient cancels 200, again 409, cancel notification", self.s12),
            ("S13", "load balancing: >= 2 directory instances answer", self.s13),
            ("S14", "refresh token gives a new access token", self.s14),
            ("S15", "Consul lists every service, all passing", self.s15),
        ]
        dependencies = {"S04": "S03", "S06": "S05", "S07": "S06", "S08": "S06", "S09": "S07", "S10": "S07",
                        "S11": "S08", "S12": "S07", "S14": "S03"}
        needed = {"S03": "patient", "S05": "doctor", "S06": "slots", "S07": "appointment", "S08": "other_patient"}
        for cid, description, fn in checks:
            dep = dependencies.get(cid)
            if dep and needed.get(dep) not in self.ctx:
                self.failed += 1
                print(f"FAIL {cid} {description}: skipped because {dep} failed")
                continue
            self.check(cid, description, fn)
        warn = f" ({self.warned} warning)" if self.warned else ""
        print(f"SMOKE SUMMARY: {self.passed} passed, {self.failed} failed{warn}")
        return 0 if self.failed == 0 else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--gateway", default="http://localhost")
    parser.add_argument("--consul", default=None, help="default: http://<gateway host>:8500")
    parser.add_argument("--admin-email", default=None, help="accepted for symmetry with seed_demo.py")
    parser.add_argument("--admin-password", default=None)
    parser.add_argument("--doctor-email", default="dr.amine.benali@sehatii.demo")
    parser.add_argument("--doctor-password", default="Docteur2026")
    parser.add_argument("--direct", action="store_true", help="call the services on ports 8000-8004, no Traefik")
    sys.exit(Smoke(parser.parse_args()).run())


if __name__ == "__main__":
    main()
