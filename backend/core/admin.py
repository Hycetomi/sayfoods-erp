from typing import Any

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import Location, Notification, StaffProfile, User


@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "can_repackage", "is_active")
    list_filter = ("can_repackage", "is_active")
    search_fields = ("name", "code")


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display: Any = ("username", "email", "role", "assigned_location", "is_active")
    list_filter: Any = ("role", "assigned_location", "is_active")
    fieldsets: Any = (BaseUserAdmin.fieldsets or ()) + (
        ("Sayfoods RBAC", {"fields": ("role", "assigned_location", "phone")}),
    )


@admin.register(StaffProfile)
class StaffProfileAdmin(admin.ModelAdmin):
    list_display = ("full_name", "job_title", "location", "employment_status", "base_salary")
    list_filter = ("location", "employment_status")
    search_fields = ("full_name", "phone", "job_title")


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("title", "recipient", "notification_type", "is_read", "created_at")
    list_filter = ("notification_type", "is_read")
