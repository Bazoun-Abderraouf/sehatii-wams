from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Start-up step: ui-service only stores Django sessions; nothing to load."

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS("ui ready"))
