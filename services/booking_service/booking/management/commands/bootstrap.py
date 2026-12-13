from django.core.management.base import BaseCommand

from booking.outbox import publish_pending


class Command(BaseCommand):
    help = "Start-up step: no reference data here; retry any event left pending in the outbox."

    def handle(self, *args, **options):
        count = publish_pending()
        self.stdout.write(self.style.SUCCESS(f"booking ready; {count} pending event(s) published"))
