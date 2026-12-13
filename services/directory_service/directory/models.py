from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

SLOT_CHOICES = [(15, "15 min"), (20, "20 min"), (30, "30 min"), (45, "45 min"), (60, "60 min")]

WEEKDAYS_FR = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]


class Specialty(models.Model):
    code = models.SlugField(unique=True)
    name_fr = models.CharField(max_length=100)

    class Meta:
        ordering = ["name_fr"]
        verbose_name_plural = "specialties"

    def __str__(self):
        return self.name_fr


class Wilaya(models.Model):
    code = models.PositiveSmallIntegerField(unique=True, validators=[MinValueValidator(1), MaxValueValidator(58)])
    name = models.CharField(max_length=60)

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return f"{self.code:02d} - {self.name}"


class DoctorProfile(models.Model):
    # The auth-service account id: no foreign key across services.
    account_id = models.PositiveIntegerField(unique=True)
    full_name = models.CharField(max_length=150)
    specialty = models.ForeignKey(Specialty, on_delete=models.PROTECT, related_name="doctors")
    wilaya = models.ForeignKey(Wilaya, on_delete=models.PROTECT, related_name="doctors")
    address = models.CharField(max_length=255, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    bio = models.TextField(blank=True)
    consultation_fee_dzd = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    slot_minutes = models.PositiveSmallIntegerField(choices=SLOT_CHOICES, default=30)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["full_name", "id"]

    def __str__(self):
        return f"Dr {self.full_name}"


class WeeklyAvailability(models.Model):
    doctor = models.ForeignKey(DoctorProfile, on_delete=models.CASCADE, related_name="availabilities")
    weekday = models.PositiveSmallIntegerField(validators=[MaxValueValidator(6)])  # 0 = Monday ... 6 = Sunday
    start_time = models.TimeField()
    end_time = models.TimeField()

    class Meta:
        ordering = ["weekday", "start_time"]
        verbose_name_plural = "weekly availabilities"

    def __str__(self):
        return f"{WEEKDAYS_FR[self.weekday]} {self.start_time:%H:%M}-{self.end_time:%H:%M}"
