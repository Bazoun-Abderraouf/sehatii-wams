"""Server-side calls from the UI to the APIs, always through Traefik (GATEWAY_URL).

* adds ``Authorization: Bearer <access>`` from the Django session;
* on a 401, refreshes the access token once and retries;
* if the refresh fails too, clears the session and raises ``SessionExpired``;
* a network error or a 502/503/504 raises ``ApiUnavailable``.
``portal.middleware.ApiErrorMiddleware`` turns those two into friendly pages.
"""
import base64
import json
import logging

import requests
from django.conf import settings

log = logging.getLogger("sehatii.ui.api")


class ApiUnavailable(Exception):
    pass


class SessionExpired(Exception):
    pass


def decode_claims(token):
    """Read the JWT payload WITHOUT verifying it — for display only.

    Security is enforced by the APIs, which verify every token's signature.
    """
    try:
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        return json.loads(base64.urlsafe_b64decode(payload.encode()))
    except Exception:
        return {}


def store_tokens(request, access, refresh=None):
    claims = decode_claims(access)
    request.session["access"] = access
    if refresh:
        request.session["refresh"] = refresh
    request.session["role"] = claims.get("role")
    request.session["user_id"] = int(claims.get("user_id") or 0)
    request.session["full_name"] = claims.get("full_name", "")
    request.session["email"] = claims.get("email", "")


def _send(method, path, json_body=None, params=None, token=None):
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        response = requests.request(
            method, f"{settings.GATEWAY_URL}{path}", json=json_body, params=params, headers=headers,
            timeout=settings.API_TIMEOUT_SECONDS,
        )
    except requests.RequestException as exc:
        log.warning("%s %s failed: %s", method, path, exc)
        raise ApiUnavailable(str(exc)) from exc
    if response.status_code in (502, 503, 504):
        raise ApiUnavailable(f"{method} {path} -> {response.status_code}")
    return response


def refresh_access(request):
    refresh = request.session.get("refresh")
    if not refresh:
        return False
    r = _send("POST", "/api/auth/token/refresh/", {"refresh": refresh})
    if r.status_code != 200:
        return False
    store_tokens(request, r.json()["access"])
    return True


def call(request, method, path, json=None, params=None, auth=True, retry=True):
    token = request.session.get("access") if auth else None
    response = _send(method, path, json, params, token)
    if response.status_code == 401 and token and retry:
        if refresh_access(request):
            response = _send(method, path, json, params, request.session["access"])
        else:
            request.session.flush()
            raise SessionExpired()
    return response


def get(request, path, **kwargs):
    return call(request, "GET", path, **kwargs)


def post(request, path, json=None, **kwargs):
    return call(request, "POST", path, json=json, **kwargs)


def patch(request, path, json=None, **kwargs):
    return call(request, "PATCH", path, json=json, **kwargs)


def delete(request, path, **kwargs):
    return call(request, "DELETE", path, **kwargs)


def data(response):
    try:
        return response.json()
    except ValueError:
        return {}


def error_text(response, default="Une erreur est survenue."):
    """Flatten a DRF error body into one French sentence."""
    body = data(response)
    if isinstance(body, dict):
        if "detail" in body and isinstance(body["detail"], str):
            return body["detail"]
        parts = []
        for field, errors in body.items():
            if field == "code":
                continue
            if isinstance(errors, list):
                errors = " ".join(str(e) for e in errors)
            parts.append(str(errors) if field == "non_field_errors" else f"{field} : {errors}")
        if parts:
            return " ".join(parts)
    if isinstance(body, list) and body:
        return " ".join(str(e) for e in body)
    return default
