from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import Account, Role


class RegisterSerializer(serializers.ModelSerializer):
    """Self-registration: always creates a PATIENT."""

    password = serializers.CharField(write_only=True, min_length=8, style={"input_type": "password"})

    class Meta:
        model = Account
        fields = ["id", "email", "full_name", "phone", "password", "role"]
        read_only_fields = ["id", "role"]

    def validate_email(self, value):
        value = value.strip().lower()
        if Account.objects.filter(email=value).exists():
            raise serializers.ValidationError("Un compte existe déjà avec cet email.")
        return value

    def create(self, validated_data):
        password = validated_data.pop("password")
        return Account.objects.create_user(password=password, role=Role.PATIENT, **validated_data)


class AccountSerializer(serializers.ModelSerializer):
    """Account as seen by its owner (``/me/``) — never the password."""

    class Meta:
        model = Account
        fields = ["id", "email", "full_name", "phone", "role", "is_active", "date_joined"]
        read_only_fields = fields


class AdminAccountSerializer(serializers.ModelSerializer):
    """Accounts managed by an admin: create with any role; edit a few fields."""

    password = serializers.CharField(write_only=True, min_length=8, required=False)

    class Meta:
        model = Account
        fields = ["id", "email", "full_name", "phone", "role", "is_active", "date_joined", "password"]
        read_only_fields = ["id", "date_joined"]

    def validate_email(self, value):
        value = value.strip().lower()
        qs = Account.objects.filter(email=value)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Un compte existe déjà avec cet email.")
        return value

    def validate(self, attrs):
        if self.instance is None and not attrs.get("password"):
            raise serializers.ValidationError({"password": ["Ce champ est obligatoire."]})
        if self.instance is not None and ("email" in attrs or "password" in attrs):
            raise serializers.ValidationError("Seuls full_name, phone, is_active et role sont modifiables.")
        return attrs

    def create(self, validated_data):
        password = validated_data.pop("password")
        role = validated_data.get("role", Role.PATIENT)
        validated_data["is_staff"] = role == Role.ADMIN
        return Account.objects.create_user(password=password, **validated_data)

    def update(self, instance, validated_data):
        for field in ("full_name", "phone", "is_active", "role"):
            if field in validated_data:
                setattr(instance, field, validated_data[field])
        instance.is_staff = instance.role == Role.ADMIN
        instance.save()
        return instance


class SehatiiTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Adds the custom claims the other services rely on."""

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["role"] = user.role
        token["email"] = user.email
        token["full_name"] = user.full_name
        return token

    def validate(self, attrs):
        attrs[self.username_field] = (attrs.get(self.username_field) or "").strip().lower()
        return super().validate(attrs)
