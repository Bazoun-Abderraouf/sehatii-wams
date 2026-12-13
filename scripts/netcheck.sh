#!/usr/bin/env bash
# Per-laptop network check (Linux): shows this laptop's IP and tests the infra laptop's ports.
#   ./scripts/netcheck.sh <infra-ip>
set -u
INFRA=${1:-}
if [ -z "$INFRA" ]; then echo "usage: ./scripts/netcheck.sh <infra-ip>"; exit 1; fi
echo "This laptop: $(hostname)"
echo "IPv4 addresses: $(hostname -I 2>/dev/null || ip -4 -o addr show | awk '{print $4}' | tr '\n' ' ')"
FAILED=0
for PORT in 8500 5672 80 8080; do
  if timeout 3 bash -c "</dev/tcp/$INFRA/$PORT" 2>/dev/null; then
    echo "OK    $INFRA:$PORT"
  else
    echo "FAIL  $INFRA:$PORT"
    FAILED=1
  fi
done
if [ $FAILED -eq 0 ]; then echo "NETCHECK: all OK"; else echo "NETCHECK: some ports unreachable (firewall on the infra laptop? same Wi-Fi? infra started?)"; fi
exit $FAILED
