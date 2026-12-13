import time

from django.core.management.base import BaseCommand

from booking.models import OutboxEvent
from booking.outbox import publish_pending


class Command(BaseCommand):
    help = "Publish pending outbox events to RabbitMQ (once, or every 5 seconds with --loop)."

    def add_arguments(self, parser):
        parser.add_argument("--loop", action="store_true")
        parser.add_argument("--interval", type=int, default=5)

    def handle(self, *args, **options):
        while True:
            count = publish_pending()
            left = OutboxEvent.objects.filter(published_at__isnull=True).count()
            self.stdout.write(f"published {count} event(s); {left} pending")
            if not options["loop"]:
                break
            time.sleep(options["interval"])
