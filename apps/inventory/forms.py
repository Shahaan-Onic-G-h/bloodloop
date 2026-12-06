from datetime import date

from django import forms

from apps.bloodbanks.models import BloodBank
from apps.accounts.models import User
from .models import BloodUnit


class UnitForm(forms.ModelForm):
    donor_email = forms.EmailField(required=False, label="Donor email (optional)")

    class Meta:
        model = BloodUnit
        fields = ("blood_group", "component", "volume_ml", "collected_on", "expiry_date", "storage_location")
        widgets = {"collected_on": forms.DateInput(attrs={"type": "date"}), "expiry_date": forms.DateInput(attrs={"type": "date"})}

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.fields["storage_location"].required = True
        for f in self.fields.values():
            f.widget.attrs["class"] = "form-select" if isinstance(f.widget, forms.Select) else "form-control"

    def clean(self):
        d = super().clean()
        if d.get("collected_on") and d.get("expiry_date") and d["expiry_date"] <= d["collected_on"]:
            self.add_error("expiry_date", "Expiry must be after the collection date.")
        if d.get("collected_on") and d["collected_on"] > date.today():
            self.add_error("collected_on", "Collection date cannot be in the future.")
        if d.get("volume_ml") is not None and not 1 <= d["volume_ml"] <= 1000:
            self.add_error("volume_ml", "Volume must be between 1 and 1,000 ml.")
        email = d.get("donor_email")
        self.donor = None
        if email:
            self.donor = User.objects.filter(email__iexact=email, role="donor").first()
            if not self.donor:
                self.add_error("donor_email", "No registered donor has this email.")
        return d


class BankProfileForm(forms.ModelForm):
    class Meta:
        model = BloodBank
        fields = ("name", "city", "address", "phone", "license_no", "latitude", "longitude")

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        for f in self.fields.values():
            f.widget.attrs["class"] = "form-control"
