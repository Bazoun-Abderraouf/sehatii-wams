"""Consul registration and client-side discovery over Consul's HTTP API.

* ``register`` -> ``PUT /v1/agent/service/register`` with an HTTP health check
* ``discover`` -> ``GET /v1/health/service/<name>?passing=true``
"""
import logging
import os
import random
import time

import requests

log = logging.getLogger("sehatii.consul")

_CACHE = {}
CACHE_SECONDS = 5


def consul_url():
    return os.environ.get("CONSUL_URL", "http://localhost:8500").rstrip("/")


def service_id(name, advertise_host, port):
    return f"{name}-{advertise_host}-{port}"


def traefik_tags(name, prefix, priority=None):
    """Tags that the Traefik Consul Catalog provider turns into routes."""
    tags = [
        "traefik.enable=true",
        f"traefik.http.routers.{name}.rule=PathPrefix(`{prefix}`)",
        f"traefik.http.routers.{name}.entrypoints=web",
        f"traefik.http.services.{name}.loadbalancer.healthcheck.path=/health/",
        f"traefik.http.services.{name}.loadbalancer.healthcheck.interval=10s",
    ]
    if priority is not None:
        tags.append(f"traefik.http.routers.{name}.priority={priority}")
    return tags


def registration_body(name, port, advertise_host, tags=None, meta=None):
    return {
        "ID": service_id(name, advertise_host, port),
        "Name": name,
        "Address": advertise_host,
        "Port": int(port),
        "Tags": list(tags or []),
        "Meta": dict(meta or {}),
        "Check": {
            "HTTP": f"http://{advertise_host}:{port}/health/",
            "Interval": "10s",
            "Timeout": "3s",
            "DeregisterCriticalServiceAfter": "1m",
        },
    }


def register(name, port, advertise_host, tags=None, meta=None, retry_seconds=60, wait=3):
    """Register this instance; retry every ``wait`` seconds for ``retry_seconds``."""
    body = registration_body(name, port, advertise_host, tags, meta)
    deadline = time.monotonic() + retry_seconds
    while True:
        try:
            r = requests.put(f"{consul_url()}/v1/agent/service/register", json=body, timeout=5)
            r.raise_for_status()
            log.info("registered %s in Consul", body["ID"])
            return body["ID"]
        except requests.RequestException as exc:
            if time.monotonic() >= deadline:
                raise RuntimeError(f"Consul registration failed: {exc}") from exc
            log.warning("Consul not reachable (%s), retrying in %ss", exc, wait)
            time.sleep(wait)


def deregister(sid):
    r = requests.put(f"{consul_url()}/v1/agent/service/deregister/{sid}", timeout=5)
    r.raise_for_status()


def discover(name, use_cache=True):
    """Return ``[(address, port), ...]`` of the passing instances of ``name``."""
    now = time.monotonic()
    cached = _CACHE.get(name)
    if use_cache and cached and now - cached[0] < CACHE_SECONDS:
        return cached[1]
    r = requests.get(f"{consul_url()}/v1/health/service/{name}", params={"passing": "true"}, timeout=3)
    r.raise_for_status()
    instances = []
    for entry in r.json():
        svc = entry.get("Service", {})
        address = svc.get("Address") or entry.get("Node", {}).get("Address")
        instances.append((address, int(svc.get("Port"))))
    _CACHE[name] = (now, instances)
    return instances


def pick(name):
    """A random passing instance as ``(address, port)``; ``LookupError`` if none."""
    instances = discover(name)
    if not instances:
        raise LookupError(f"no passing instance of {name} in Consul")
    return random.choice(instances)


def clear_cache():
    _CACHE.clear()


def register_from_settings(retry_seconds=60):
    """Register this instance using the Django settings / environment."""
    from django.conf import settings

    name = settings.SERVICE_NAME
    port = int(settings.SERVICE_PORT)
    host = settings.ADVERTISE_HOST
    tags = traefik_tags(name, settings.TRAEFIK_PREFIX, getattr(settings, "TRAEFIK_PRIORITY", None))
    meta = {"instance": f"{name}@{host}:{port}"}
    return register(name, port, host, tags=tags, meta=meta, retry_seconds=retry_seconds)
