from django import forms
from django.utils import timezone
from apps.inventory.choices import BloodGroup, Component
from .models import BloodRequest


class BloodRequestForm(forms.ModelForm):
    class Meta:
        model = BloodRequest
        fields = ("patient_reference", "blood_group", "component", "units_requested", "needed_by", "urgency", "notes")
        widgets = {"patient_reference": forms.TextInput(attrs={"placeholder": "e.g. DEMO-CASE-0001"}), "needed_by": forms.DateTimeInput(attrs={"type": "datetime-local"}), "notes": forms.Textarea(attrs={"rows": 3})}

    urgency = forms.ChoiceField(choices=[("routine", "Routine"), ("urgent", "Urgent"), ("emergency", "Emergency")])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["blood_group"].choices = BloodGroup.choices
        self.fields["component"].choices = Component.choices
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-select" if isinstance(field.widget, forms.Select) else "form-control"
        self.fields["patient_reference"].label = "Non-identifying patient case reference"
        self.fields["patient_reference"].help_text = "Use your hospital’s case ID. Do not enter a patient name, date of birth, or other personal details."

    def clean_units_requested(self):
        value = self.cleaned_data["units_requested"]
        if not 1 <= value <= 100:
            raise forms.ValidationError("Request between 1 and 100 units.")
        return value

    def clean_needed_by(self):
        value = self.cleaned_data["needed_by"]
        if value <= timezone.now():
            raise forms.ValidationError("Needed-by time must be in the future.")
        return value
