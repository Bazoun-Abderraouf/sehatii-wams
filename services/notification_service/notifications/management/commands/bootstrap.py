from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Start-up step: notification-service has no reference data."

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS("notification ready"))
