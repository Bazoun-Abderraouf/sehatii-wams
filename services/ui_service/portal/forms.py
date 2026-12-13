from django import forms

WEEKDAY_CHOICES = [(6, "Dimanche"), (0, "Lundi"), (1, "Mardi"), (2, "Mercredi"), (3, "Jeudi"), (4, "Vendredi"), (5, "Samedi")]
SLOT_CHOICES = [(15, "15 min"), (20, "20 min"), (30, "30 min"), (45, "45 min"), (60, "60 min")]


class LoginForm(forms.Form):
    email = forms.EmailField(label="Email")
    password = forms.CharField(label="Mot de passe", widget=forms.PasswordInput)


class RegisterForm(forms.Form):
    full_name = forms.CharField(label="Nom complet", max_length=150)
    email = forms.EmailField(label="Email")
    phone = forms.CharField(label="Téléphone", max_length=20, required=False)
    password = forms.CharField(label="Mot de passe (8 caractères minimum)", min_length=8, widget=forms.PasswordInput)
    password2 = forms.CharField(label="Confirmer le mot de passe", widget=forms.PasswordInput)

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("password") and cleaned.get("password") != cleaned.get("password2"):
            self.add_error("password2", "Les mots de passe ne correspondent pas.")
        return cleaned


class CancelForm(forms.Form):
    reason = forms.CharField(label="Motif", max_length=255, required=False)


class AvailabilityForm(forms.Form):
    weekday = forms.TypedChoiceField(label="Jour", choices=WEEKDAY_CHOICES, coerce=int)
    start_time = forms.TimeField(label="Début", widget=forms.TimeInput(attrs={"type": "time"}))
    end_time = forms.TimeField(label="Fin", widget=forms.TimeInput(attrs={"type": "time"}))


class SlotLengthForm(forms.Form):
    slot_minutes = forms.TypedChoiceField(label="Durée d'un créneau", choices=SLOT_CHOICES, coerce=int)


class DoctorProfileForm(forms.Form):
    bio = forms.CharField(label="Présentation", widget=forms.Textarea(attrs={"rows": 4}), required=False)
    address = forms.CharField(label="Adresse du cabinet", max_length=255, required=False)
    phone = forms.CharField(label="Téléphone", max_length=20, required=False)
    consultation_fee_dzd = forms.DecimalField(label="Tarif (DZD)", min_value=0, max_digits=8, decimal_places=2)


class DirectoryProfileForm(forms.Form):
    """The directory part of a doctor (used by the admin)."""

    specialty = forms.ChoiceField(label="Spécialité")
    wilaya = forms.TypedChoiceField(label="Wilaya", coerce=int)
    address = forms.CharField(label="Adresse du cabinet", max_length=255, required=False)
    consultation_fee_dzd = forms.DecimalField(label="Tarif (DZD)", min_value=0, max_digits=8, decimal_places=2, initial=2000)
    slot_minutes = forms.TypedChoiceField(label="Durée d'un créneau", choices=SLOT_CHOICES, coerce=int, initial=30)

    def __init__(self, *args, specialties=(), wilayas=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["specialty"].choices = [(s["code"], s["name_fr"]) for s in specialties]
        self.fields["wilaya"].choices = [(w["code"], f"{w['code']:02d} - {w['name']}") for w in wilayas]


class DoctorCreateForm(DirectoryProfileForm):
    full_name = forms.CharField(label="Nom complet", max_length=150)
    email = forms.EmailField(label="Email")
    phone = forms.CharField(label="Téléphone", max_length=20, required=False)
    password = forms.CharField(label="Mot de passe initial", min_length=8, widget=forms.PasswordInput)

    field_order = ["full_name", "email", "phone", "password", "specialty", "wilaya", "address",
                   "consultation_fee_dzd", "slot_minutes"]
