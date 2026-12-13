from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from sehatii_common.keys import fetch_public_key


class Command(BaseCommand):
    help = "Fetch auth-service's RS256 public key (Consul first, then the gateway) into keys/jwt_public.pem."

    def add_arguments(self, parser):
        parser.add_argument("--retry-seconds", type=int, default=60)

    def handle(self, *args, **options):
        target = settings.BASE_DIR / "keys" / "jwt_public.pem"
        try:
            url = fetch_public_key(target, retry_seconds=options["retry_seconds"])
        except RuntimeError as exc:
            raise CommandError(str(exc))
        self.stdout.write(self.style.SUCCESS(f"public key saved to {target} (from {url})"))
