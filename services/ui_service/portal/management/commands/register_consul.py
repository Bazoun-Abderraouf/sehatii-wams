from django.core.management.base import BaseCommand, CommandError

from sehatii_common.consul import register_from_settings


class Command(BaseCommand):
    help = "Register this instance in Consul (with its /health/ check and Traefik tags)."

    def add_arguments(self, parser):
        parser.add_argument("--retry-seconds", type=int, default=60)

    def handle(self, *args, **options):
        try:
            sid = register_from_settings(retry_seconds=options["retry_seconds"])
        except RuntimeError as exc:
            raise CommandError(str(exc))
        self.stdout.write(self.style.SUCCESS(f"registered in Consul as {sid}"))
