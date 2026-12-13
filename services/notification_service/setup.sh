#!/usr/bin/env bash
# Create .venv and install notification-service's requirements (Python 3.12 or newer).
set -eu
cd "$(dirname "$0")"
PYTHON=${PYTHON:-python3}
"$PYTHON" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else "Python 3.12+ is required, found " + sys.version.split()[0])'
[ -d .venv ] || "$PYTHON" -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
echo "setup done for notification-service. Next: ./run.sh <infra-ip> <my-ip>"
