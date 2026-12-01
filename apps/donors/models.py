from django.conf import settings
from django.db import models

from apps.inventory.choices import BloodGroup


class DonorProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="donor_profile")
    blood_group = models.CharField(max_length=3, choices=BloodGroup.choices, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    city = models.CharField(max_length=80, blank=True)
    available_to_contact = models.BooleanField(default=True)
    emergency_opt_in = models.BooleanField(default=False)
    rare_registry_opt_in = models.BooleanField(default=False)
    rare_verified = models.BooleanField(default=False)
    is_demo = models.BooleanField(default=False)
    last_donation_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "donor_profiles"
        indexes = [models.Index(fields=["blood_group", "city"])]


class RareDonorRegistry(models.Model):
    donor = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="rare_registry")
    blood_group = models.CharField(max_length=3)
    phenotype = models.CharField(max_length=120, blank=True)
    opted_in = models.BooleanField(default=False)
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="verified_rare_donors")
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_demo = models.BooleanField(default=False)

    class Meta:
        db_table = "rare_donor_registry"
