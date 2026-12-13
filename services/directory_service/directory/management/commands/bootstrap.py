from django.core.management.base import BaseCommand

from directory.models import Specialty, Wilaya
from directory.reference_data import load_reference_data


class Command(BaseCommand):
    help = "Idempotent reference data: the 58 wilayas and the specialties."

    def handle(self, *args, **options):
        load_reference_data(Specialty, Wilaya)
        self.stdout.write(self.style.SUCCESS(f"{Wilaya.objects.count()} wilayas, {Specialty.objects.count()} specialties"))
