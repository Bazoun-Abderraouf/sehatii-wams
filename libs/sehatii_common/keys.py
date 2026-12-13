"""auth-service's RS256 public key: load it, and fetch it at start-up."""
import logging
import os
import time
from pathlib import Path

import requests

from . import consul

log = logging.getLogger("sehatii.jwt")


def load_public_key(base_dir):
    """Read the cached public key; empty string if not fetched yet."""
    candidates = [Path(base_dir) / "keys" / "jwt_public.pem"]
    if os.environ.get("JWT_PUBLIC_KEY_PATH"):
        candidates.append(Path(os.environ["JWT_PUBLIC_KEY_PATH"]))
    for path in candidates:
        if path.exists():
            return path.read_text(encoding="utf-8")
    return ""


def fetch_public_key(target, retry_seconds=60, wait=3):
    """Get ``/api/auth/public-key/`` (Consul first, then the gateway) and save it."""
    target = Path(target)
    deadline = time.monotonic() + retry_seconds
    gateway = os.environ.get("GATEWAY_URL", "").rstrip("/")
    last_error = None
    while True:
        urls = []
        try:
            host, port = consul.pick("auth")
            urls.append(f"http://{host}:{port}/api/auth/public-key/")
        except Exception as exc:  # Consul down or auth not registered yet
            last_error = exc
        if gateway:
            urls.append(f"{gateway}/api/auth/public-key/")
        for url in urls:
            try:
                r = requests.get(url, timeout=5)
                r.raise_for_status()
                pem = r.json()["public_key"]
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(pem, encoding="utf-8")
                return url
            except Exception as exc:
                last_error = exc
        if time.monotonic() >= deadline:
            raise RuntimeError(f"could not fetch the public key: {last_error}")
        log.warning("public key not available yet (%s), retrying in %ss", last_error, wait)
        time.sleep(wait)
