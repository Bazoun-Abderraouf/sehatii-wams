#!/usr/bin/env bash
# Start notification-service.
#   ./run.sh <infra-ip> <my-ip> [port]   on a laptop, after ./setup.sh
#   ./run.sh --from-env                  in Docker (the environment is already set)
# Steps, identical everywhere: migrate, bootstrap, fetch_public_key, register_consul, waitress.
set -eu
cd "$(dirname "$0")"
DEFAULT_PORT=8004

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
      echo "SERVICE_NAME=notification"
      echo "DJANGO_SECRET_KEY=$("$PY" -c 'import secrets; print(secrets.token_urlsafe(50))')"
      echo "DJANGO_DEBUG=0"
      echo "TZ_NAME=Africa/Algiers"
    } > .env
  [ -n "${RABBITMQ_PASSWORD:-}" ] || read -rsp "RabbitMQ password (RABBITMQ_PASSWORD from the infra laptop): " RABBITMQ_PASSWORD; echo
  echo "RABBITMQ_USER=sehatii" >> .env
  echo "RABBITMQ_PASSWORD=$RABBITMQ_PASSWORD" >> .env
  fi
  # The parameters always win over .env, so a new network or port needs no edit.
  export SERVICE_NAME=notification
  export SERVICE_PORT="$PORT"
  export ADVERTISE_HOST="$MY_IP"
  export CONSUL_URL="http://$INFRA_IP:8500"
  export GATEWAY_URL="http://$INFRA_IP"
  export RABBITMQ_HOST="$INFRA_IP"
fi
SERVICE_PORT=${SERVICE_PORT:-$DEFAULT_PORT}

"$PY" manage.py migrate --noinput
"$PY" manage.py bootstrap
"$PY" manage.py fetch_public_key || echo "WARNING: public key not fetched yet; tokens will be refused (401) until you restart this service after auth is up."
"$PY" manage.py register_consul
echo "notification-service listening on 0.0.0.0:$SERVICE_PORT (advertised as ${ADVERTISE_HOST:-?})"
if [ "$FROM_ENV" = "1" ]; then
  # In Docker Compose the worker is its own container.
  exec "$PY" -m waitress --listen="0.0.0.0:$SERVICE_PORT" --threads=8 notification_service.wsgi:application
fi
# On a laptop: the RabbitMQ worker runs next to the API, and stops with it.
"$PY" manage.py consume_events &
WORKER_PID=$!
trap 'kill "$WORKER_PID" 2>/dev/null || true' EXIT INT TERM
echo "worker started (pid $WORKER_PID)"
"$PY" -m waitress --listen="0.0.0.0:$SERVICE_PORT" --threads=8 notification_service.wsgi:application
