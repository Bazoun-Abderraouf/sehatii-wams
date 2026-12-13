#!/usr/bin/env python3
"""Multi-server proof: what Consul and Traefik see, instance by instance.

  python scripts/check_deployment.py --consul http://<infra-ip>:8500 --traefik http://<infra-ip>:8080

Prints service | instance id | address:port | health | Traefik backend URL,
then "DISTINCT HOSTS: <n> (<ips>)", and writes the same text to
docs/deployment-proof/check_deployment_<timestamp>.txt.
"""
import argparse
from datetime import datetime
from pathlib import Path

import requests

SERVICES = ["auth", "directory", "booking", "notification", "ui"]


def get(url):
    r = requests.get(url, timeout=5)
    r.raise_for_status()
    return r.json()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--consul", default="http://localhost:8500")
    parser.add_argument("--traefik", default="http://localhost:8080")
    parser.add_argument("--out-dir", default=str(Path(__file__).resolve().parents[1] / "docs" / "deployment-proof"))
    args = parser.parse_args()
    consul, traefik = args.consul.rstrip("/"), args.traefik.rstrip("/")

    out = [f"Sehatii deployment check, {datetime.now().isoformat(timespec='seconds')}",
           f"Consul: {consul}   Traefik: {traefik}", ""]

    nodes = get(f"{consul}/v1/catalog/nodes")
    members = get(f"{consul}/v1/agent/members")
    leader = get(f"{consul}/v1/status/leader")
    out.append(f"Consul leader: {leader}")
    out.append("Consul nodes: " + ", ".join(f"{n['Node']} ({n['Address']})" for n in nodes))
    out.append("Consul members: " + ", ".join(f"{m['Name']} {m['Addr']} status={m['Status']}" for m in members))
    catalog = get(f"{consul}/v1/catalog/services")
    out.append("Catalog services: " + ", ".join(sorted(catalog)))
    out.append("")

    # Traefik: which server URLs does each service balance over?
    backends = {}
    try:
        for svc in get(f"{traefik}/api/http/services"):
            name = svc["name"].split("@")[0]
            urls = [s["url"] for s in svc.get("loadBalancer", {}).get("servers", [])]
            status = svc.get("serverStatus", {})
            backends[name] = [(u, status.get(u, "?")) for u in urls]
        routers = get(f"{traefik}/api/http/routers")
        router_lines = [f"  {r['name']}: {r.get('rule')} -> {r.get('service')} [{r.get('status')}]" for r in routers]
    except requests.RequestException as exc:
        router_lines = [f"  Traefik API not reachable: {exc}"]

    rows = [("SERVICE", "INSTANCE ID", "ADDRESS:PORT", "HEALTH", "TRAEFIK BACKEND")]
    hosts = set()
    all_passing = True
    for name in SERVICES:
        entries = get(f"{consul}/v1/health/service/{name}")
        if not entries:
            rows.append((name, "-", "-", "NOT REGISTERED", "-"))
            all_passing = False
            continue
        for e in entries:
            svc = e["Service"]
            address = svc.get("Address") or e["Node"]["Address"]
            states = sorted({c["Status"] for c in e["Checks"]})
            health = "passing" if states == ["passing"] else "/".join(states)
            all_passing &= health == "passing"
            url = f"http://{address}:{svc['Port']}"
            backend = next((f"{u} ({s})" for u, s in backends.get(name, []) if u.rstrip("/") == url), "not in Traefik")
            rows.append((name, svc["ID"], f"{address}:{svc['Port']}", health, backend))
            hosts.add(address)

    widths = [max(len(r[i]) for r in rows) for i in range(5)]
    out += ["  ".join(v.ljust(w) for v, w in zip(row, widths)) for row in rows]
    out += ["", "Traefik routers:"] + router_lines + [""]
    out.append(f"ALL PASSING: {'yes' if all_passing else 'NO'}")
    out.append(f"DISTINCT HOSTS: {len(hosts)} ({', '.join(sorted(hosts))})")

    text = "\n".join(out)
    print(text)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"check_deployment_{datetime.now():%Y%m%d_%H%M%S}.txt"
    path.write_text(text + "\n", encoding="utf-8")
    print(f"\nwritten to {path}")


if __name__ == "__main__":
    main()
