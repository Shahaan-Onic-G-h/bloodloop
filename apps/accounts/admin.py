from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class BloodloopUserAdmin(UserAdmin):
    list_display = ("username", "email", "role", "is_verified", "is_active", "created_at")
    list_filter = ("role", "is_verified", "is_active")
    search_fields = ("username", "email", "phone")
    fieldsets = UserAdmin.fieldsets + (("BLOODLOOP", {"fields": ("role", "phone", "is_verified")}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("BLOODLOOP", {"fields": ("email", "role", "phone")}),)
