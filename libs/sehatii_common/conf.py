"""Tiny configuration helpers used by every service's settings.py.

``load_env`` reads ``KEY=VALUE`` lines from a ``.env`` file into
``os.environ`` without overwriting variables that are already set (so the
real environment, e.g. Docker Compose, always wins).
"""
import os
from pathlib import Path


def load_env(path):
    path = Path(path)
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


def env(name, default=""):
    return os.environ.get(name, default)


def env_bool(name, default=False):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


def env_list(name, default=""):
    return [item.strip() for item in env(name, default).split(",") if item.strip()]


def sqlite_database(base_dir, name="db.sqlite3"):
    """SQLite settings shared by every service (see docs/ARCHITECTURE.md).

    ``timeout`` and ``IMMEDIATE`` transactions make concurrent writers wait
    instead of failing with "database is locked"; WAL lets readers work while
    one writer writes.
    """
    db_dir = Path(env("DB_DIR", str(base_dir)))
    db_dir.mkdir(parents=True, exist_ok=True)
    return {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": db_dir / name,
            "OPTIONS": {
                "timeout": 20,
                "transaction_mode": "IMMEDIATE",
                "init_command": "PRAGMA journal_mode=WAL;",
            },
        }
    }
