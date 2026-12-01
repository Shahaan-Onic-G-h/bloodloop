from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.db import transaction
from apps.inventory.choices import BloodGroup

from .models import ContactMessage, User

SELF_SERVE = [(v, l) for v, l in User.Role.choices if v != User.Role.ADMIN]


class RegisterForm(UserCreationForm):
    role = forms.ChoiceField(choices=SELF_SERVE, label="I am registering as")
    organisation = forms.CharField(max_length=150, required=False, label="Hospital / blood bank name")
    blood_group = forms.ChoiceField(choices=[("", "Select blood group")] + list(BloodGroup.choices), required=False, label="Blood group (optional)")

    class Meta:
        model = User
        fields = ("username", "first_name", "last_name", "email", "phone", "role")

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.fields["email"].required = True
        self.fields["blood_group"].widget.attrs["class"] = "form-select"
        for f in self.fields.values():
            f.widget.attrs["class"] = "form-select" if isinstance(f, forms.ChoiceField) else "form-control"

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def clean(self):
        data = super().clean()
        if data.get("role") in (User.Role.HOSPITAL, User.Role.BLOOD_BANK) and not data.get("organisation"):
            self.add_error("organisation", "Enter the institution's name.")
        return data

    @transaction.atomic
    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = self.cleaned_data["role"]
        user.is_verified = user.role == User.Role.DONOR  # institutions need admin verification
        if user.role != User.Role.DONOR:
            user.last_name = user.last_name or ""
            user.first_name = self.cleaned_data["organisation"]
        if commit:
            user.save()
            if user.role == User.Role.BLOOD_BANK:
                from apps.bloodbanks.models import BloodBank
                BloodBank.objects.create(user=user, name=self.cleaned_data["organisation"])
            elif user.role == User.Role.HOSPITAL:
                from apps.hospitals.models import Hospital
                Hospital.objects.create(user=user, name=self.cleaned_data["organisation"])
            else:
                from apps.donors.models import DonorProfile
                DonorProfile.objects.create(user=user, blood_group=self.cleaned_data.get("blood_group", ""))
        return user


class LoginForm(AuthenticationForm):
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        for f in self.fields.values():
            f.widget.attrs["class"] = "form-control"


class ContactForm(forms.ModelForm):
    class Meta:
        model = ContactMessage
        fields = ("name", "email", "subject", "message")
        widgets = {"message": forms.Textarea(attrs={"rows": 5})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"
