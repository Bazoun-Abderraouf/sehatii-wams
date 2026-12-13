from datetime import datetime

from rest_framework import serializers

from .models import WEEKDAYS_FR, DoctorProfile, Specialty, WeeklyAvailability, Wilaya


class SpecialtySerializer(serializers.ModelSerializer):
    class Meta:
        model = Specialty
        fields = ["id", "code", "name_fr"]


class WilayaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Wilaya
        fields = ["id", "code", "name"]


def _minutes(t):
    return t.hour * 60 + t.minute


class WeeklyAvailabilitySerializer(serializers.ModelSerializer):
    weekday_name = serializers.SerializerMethodField()

    class Meta:
        model = WeeklyAvailability
        fields = ["id", "weekday", "weekday_name", "start_time", "end_time"]

    def get_weekday_name(self, obj):
        return WEEKDAYS_FR[obj.weekday]

    def validate_weekday(self, value):
        if not 0 <= value <= 6:
            raise serializers.ValidationError("Jour invalide (0 = lundi ... 6 = dimanche).")
        return value

    def validate(self, attrs):
        doctor = self.context.get("doctor") or (self.instance.doctor if self.instance else None)
        weekday = attrs.get("weekday", getattr(self.instance, "weekday", None))
        start = attrs.get("start_time", getattr(self.instance, "start_time", None))
        end = attrs.get("end_time", getattr(self.instance, "end_time", None))
        if start >= end:
            raise serializers.ValidationError({"end_time": ["L'heure de fin doit être après l'heure de début."]})
        length = _minutes(end) - _minutes(start)
        if doctor is not None and length % doctor.slot_minutes != 0:
            raise serializers.ValidationError(
                {"end_time": [f"La durée doit être un multiple de {doctor.slot_minutes} minutes."]}
            )
        if doctor is not None:
            others = doctor.availabilities.filter(weekday=weekday)
            if self.instance is not None:
                others = others.exclude(pk=self.instance.pk)
            for other in others:
                if start < other.end_time and other.start_time < end:
                    raise serializers.ValidationError(
                        f"Chevauchement avec le créneau {other.start_time:%H:%M}-{other.end_time:%H:%M}."
                    )
        return attrs


class DoctorSerializer(serializers.ModelSerializer):
    """Full profile: write by codes (specialty slug, wilaya number), read with names."""

    specialty = serializers.SlugRelatedField(slug_field="code", queryset=Specialty.objects.all())
    wilaya = serializers.SlugRelatedField(slug_field="code", queryset=Wilaya.objects.all())
    specialty_name = serializers.CharField(source="specialty.name_fr", read_only=True)
    wilaya_name = serializers.CharField(source="wilaya.name", read_only=True)
    availabilities = WeeklyAvailabilitySerializer(many=True, read_only=True)

    class Meta:
        model = DoctorProfile
        fields = [
            "id", "account_id", "full_name", "specialty", "specialty_name", "wilaya", "wilaya_name",
            "address", "phone", "bio", "consultation_fee_dzd", "slot_minutes", "is_active",
            "created_at", "availabilities",
        ]
        read_only_fields = ["id", "created_at"]

    def validate_consultation_fee_dzd(self, value):
        if value < 0:
            raise serializers.ValidationError("Le tarif ne peut pas être négatif.")
        return value

    def validate_slot_minutes(self, value):
        return validate_slot_change(self.instance, value)


class DoctorSelfSerializer(DoctorSerializer):
    """What a doctor may change on their own profile."""

    class Meta(DoctorSerializer.Meta):
        read_only_fields = [
            "id", "account_id", "full_name", "specialty", "wilaya", "is_active", "created_at",
        ]


def validate_slot_change(instance, value):
    """A new slot length must still divide every existing window."""
    if instance is None:
        return value
    for window in instance.availabilities.all():
        length = _minutes(window.end_time) - _minutes(window.start_time)
        if length % value != 0:
            raise serializers.ValidationError(
                f"Le créneau {window} n'est pas un multiple de {value} minutes : modifiez d'abord vos disponibilités."
            )
    return value


