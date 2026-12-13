from rest_framework import serializers

from .models import Appointment


class AppointmentSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Appointment
        fields = [
            "id", "patient_account_id", "patient_name", "doctor_id", "doctor_account_id", "doctor_name",
            "specialty_name", "wilaya_name", "start_at", "end_at", "status", "status_label",
            "cancel_reason", "created_at", "cancelled_at",
        ]
        read_only_fields = fields


class AppointmentCreateSerializer(serializers.Serializer):
    doctor_id = serializers.IntegerField(min_value=1)
    start_at = serializers.DateTimeField()


class CancelSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")

    def validate(self, attrs):
        role = self.context["role"]
        attrs["reason"] = attrs.get("reason", "").strip()
        if role in ("DOCTOR", "ADMIN") and not attrs["reason"]:
            raise serializers.ValidationError({"reason": ["Le motif est obligatoire."]})
        return attrs
