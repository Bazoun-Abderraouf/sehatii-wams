"""Synchronous call to directory-service, with client-side discovery.

1. Ask Consul for a passing ``directory`` instance and call it directly.
2. If Consul or that instance fails, fall back to the gateway (Traefik).
"""
import logging

import requests
from django.conf import settings

from sehatii_common import consul

log = logging.getLogger("sehatii.booking.directory")


class DirectoryUnavailable(Exception):
    pass


def _fetch(base_url, doctor_id):
    r = requests.get(f"{base_url}/api/directory/doctors/{doctor_id}/", timeout=settings.DIRECTORY_TIMEOUT_SECONDS)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return r.json()


def get_doctor(doctor_id):
    """The doctor's public profile (with availabilities), or None if unknown/inactive."""
    try:
        host, port = consul.pick("directory")
        doctor = _fetch(f"http://{host}:{port}", doctor_id)
        log.info("directory reached through Consul discovery (%s:%s)", host, port)
        return doctor
    except Exception as exc:
        log.warning("Consul discovery path failed (%s); falling back to the gateway", exc)
    try:
        doctor = _fetch(settings.GATEWAY_URL, doctor_id)
        log.info("directory reached through the gateway %s", settings.GATEWAY_URL)
        return doctor
    except Exception as exc:
        raise DirectoryUnavailable(str(exc)) from exc
