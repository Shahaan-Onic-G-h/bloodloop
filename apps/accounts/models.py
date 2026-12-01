from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """BLOODLOOP user: one table, four roles."""

    class Role(models.TextChoices):
        DONOR = "donor", "Donor"
        HOSPITAL = "hospital", "Hospital"
        BLOOD_BANK = "blood_bank", "Blood Bank"
        ADMIN = "admin", "Administrator"

    email = models.EmailField("email address", unique=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.DONOR, db_index=True)
    phone = models.CharField(max_length=20, blank=True)
    is_verified = models.BooleanField(default=False)
    is_demo = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "users"
        indexes = [models.Index(fields=["role", "is_verified"])]

    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.role, self.is_verified = self.Role.ADMIN, True
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.get_role_display()})"


class ContactMessage(models.Model):
    name = models.CharField(max_length=120)
    email = models.EmailField()
    subject = models.CharField(max_length=160)
    message = models.TextField(max_length=3000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "contact_messages"
        ordering = ["-created_at"]
