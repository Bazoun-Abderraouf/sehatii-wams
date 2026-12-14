# Multi-server deployment proof

Date: <to fill> · Network: <hotspot / router name> · Infra laptop (L1) IP: <to fill>

| Laptop | Owner | OS | Service | IP | Port(s) | Consul health |
|---|---|---|---|---|---|---|
| L1 | | Windows (Docker Desktop) | Consul, RabbitMQ, Traefik (Docker) | | 80, 8080, 8500, 5672, 15672 | n/a |
| L2 | | Windows | auth-service | | 8001 | |
| L3 | | Windows | directory-service (instance 1 and replica) | | 8002, 8012 | |
| L4 | | Windows | booking-service | | 8003 | |
| L5 | | Windows | notification-service (API + worker) | | 8004 | |
| L6 | | Windows | ui-service | | 8000 | |

Two-PC run ([TWO_PC_SETUP.en.md](../TWO_PC_SETUP.en.md)): PC1 holds the infrastructure, auth-service (8001) and ui-service (8000); PC2 holds directory-service (8002, 8012), booking-service (8003) and notification-service (8004). The check then prints `DISTINCT HOSTS: 2`.

## Files

- `check_deployment_<timestamp>.txt`: Consul and Traefik's view; must end with `ALL PASSING: yes` and `DISTINCT HOSTS: 5`.
- `smoke_test.txt`: must end with `SMOKE SUMMARY: 15 passed, 0 failed`.
- `consul_services.png`, `traefik_routers.png`, `traefik_directory_servers.png`, `rabbitmq_queue_waiting.png`, `rabbitmq_exchange.png`.
- `L2_ipconfig.png` ... `L6_ip.png`, and each laptop's service window.
- `photo_laptops.jpg`.
