from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from accounts.models import User


@admin.register(User)
class ShareRideUserAdmin(UserAdmin):
    """Django's standard user pages, plus our role and phone."""

    fieldsets = UserAdmin.fieldsets + (("Share-Ride", {"fields": ("role", "phone")}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("Share-Ride", {"fields": ("role", "phone")}),)
    list_display = ("username", "email", "role", "phone", "is_staff")
    list_filter = UserAdmin.list_filter + ("role",)
    search_fields = UserAdmin.search_fields + ("phone",)
