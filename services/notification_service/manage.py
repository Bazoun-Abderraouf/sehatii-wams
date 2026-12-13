#!/usr/bin/env python
"""Django's command-line utility for notification-service."""
import os
import sys
from pathlib import Path

# Shared helpers live in <repo>/libs (no packaging needed).
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "libs"))


def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "notification_service.settings")
    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
