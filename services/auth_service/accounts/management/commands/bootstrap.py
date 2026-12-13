from django.core.management.base import BaseCommand

from accounts.signals import create_first_admin, create_groups


class Command(BaseCommand):
    help = "Idempotent initial data: role groups and the first admin."

    def handle(self, *args, **options):
        create_groups()
        admin = create_first_admin()
        self.stdout.write(self.style.SUCCESS("groups ok" + (f"; admin {admin.email} created" if admin else "")))
