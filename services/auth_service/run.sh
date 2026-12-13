#!/usr/bin/env bash
# Start auth-service.
#   ./run.sh <infra-ip> <my-ip> [port]   on a laptop, after ./setup.sh
#   ./run.sh --from-env                  in Docker (the environment is already set)
# Steps, identical everywhere: migrate, bootstrap, keys, register_consul, waitress.
set -eu
cd "$(dirname "$0")"
DEFAULT_PORT=8001

if [ "${1:-}" = "--from-env" ]; then
  FROM_ENV=1
  PY=python
else
  FROM_ENV=0
  if [ $# -lt 2 ]; then
    echo "usage: ./run.sh <infra-ip> <my-ip> [port]    (example: ./run.sh 192.168.1.10 192.168.1.21)"
    exit 1
  fi
  INFRA_IP=$1
  MY_IP=$2
  PORT=${3:-$DEFAULT_PORT}
  PY=.venv/bin/python
  [ -x "$PY" ] || { echo "No .venv here: run ./setup.sh first."; exit 1; }
  if [ ! -f .env ]; then
    echo "Writing .env (first run)"
    {
      echo "SERVICE_NAME=auth"
      echo "DJANGO_SECRET_KEY=$("$PY" -c 'import secrets; print(secrets.token_urlsafe(50))')"
      echo "DJANGO_DEBUG=0"
      echo "TZ_NAME=Africa/Algiers"
    } > .env
  [ -n "${FIRST_ADMIN_EMAIL:-}" ] || read -rp "First admin email: " FIRST_ADMIN_EMAIL
  [ -n "${FIRST_ADMIN_PASSWORD:-}" ] || read -rsp "First admin password (8+ characters): " FIRST_ADMIN_PASSWORD; echo
  echo "FIRST_ADMIN_EMAIL=$FIRST_ADMIN_EMAIL" >> .env
  echo "FIRST_ADMIN_PASSWORD=$FIRST_ADMIN_PASSWORD" >> .env
  fi
  # The parameters always win over .env, so a new network or port needs no edit.
  export SERVICE_NAME=auth
  export SERVICE_PORT="$PORT"
  export ADVERTISE_HOST="$MY_IP"
  export CONSUL_URL="http://$INFRA_IP:8500"
  export GATEWAY_URL="http://$INFRA_IP"
fi
SERVICE_PORT=${SERVICE_PORT:-$DEFAULT_PORT}

"$PY" manage.py migrate --noinput
"$PY" manage.py bootstrap
# auth-service owns the RSA key pair: create it on the first run only.
if [ ! -f "${KEYS_DIR:-keys}/jwt_private.pem" ]; then
  "$PY" ../../scripts/gen_jwt_keys.py --out "${KEYS_DIR:-keys}"
fi
"$PY" manage.py register_consul
echo "auth-service listening on 0.0.0.0:$SERVICE_PORT (advertised as ${ADVERTISE_HOST:-?})"
exec "$PY" -m waitress --listen="0.0.0.0:$SERVICE_PORT" --threads=8 auth_service.wsgi:application
