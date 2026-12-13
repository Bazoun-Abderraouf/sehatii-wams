#!/usr/bin/env python3
"""A tiny stand-in for Consul's HTTP API, for testing the code without Docker.

Implements only what the services and scripts call: register/deregister,
health/service (every instance reported "passing"), catalog/services,
catalog/nodes, agent/members, status/leader. It runs no health checks.

  python scripts/dev/stub_consul.py --port 8500
"""
import argparse
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

SERVICES = {}
LOCK = threading.Lock()
NODE = {"Node": "stub-consul", "Address": "127.0.0.1"}


class Handler(BaseHTTPRequestHandler):
    def _send(self, body, status=200):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_PUT(self):
        path = urlparse(self.path).path
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        if path == "/v1/agent/service/register":
            with LOCK:
                SERVICES[body["ID"]] = body
            return self._send(None)
        if path.startswith("/v1/agent/service/deregister/"):
            with LOCK:
                SERVICES.pop(path.rsplit("/", 1)[1], None)
            return self._send(None)
        self._send({"error": "not implemented"}, 404)

    def do_GET(self):
        path = urlparse(self.path).path
        if path.startswith("/v1/health/service/"):
            name = path.rsplit("/", 1)[1]
            with LOCK:
                found = [s for s in SERVICES.values() if s["Name"] == name]
            return self._send([{
                "Node": NODE,
                "Service": {"ID": s["ID"], "Service": s["Name"], "Address": s["Address"], "Port": s["Port"], "Tags": s["Tags"]},
                "Checks": [{"Status": "passing"}],
            } for s in found])
        if path == "/v1/catalog/services":
            with LOCK:
                result = {}
                for s in SERVICES.values():
                    result.setdefault(s["Name"], s["Tags"])
            return self._send(result)
        if path == "/v1/catalog/nodes":
            return self._send([NODE])
        if path == "/v1/agent/members":
            return self._send([{"Name": NODE["Node"], "Addr": NODE["Address"], "Status": 1}])
        if path == "/v1/status/leader":
            return self._send("127.0.0.1:8300")
        self._send({"error": "not implemented"}, 404)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8500)
    args = parser.parse_args()
    print(f"stub Consul on :{args.port}")
    ThreadingHTTPServer(("0.0.0.0", args.port), Handler).serve_forever()
