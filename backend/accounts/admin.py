from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """Django's ready-made user admin (password hashing, permissions), plus our two fields."""

    list_display = ["username", "email", "tenant", "role", "is_staff"]
    list_filter = ["tenant", "role", "is_staff", "is_superuser"]
    # BaseUserAdmin.fieldsets are the sections of the edit page; add a "DeskFlow" section.
    fieldsets = BaseUserAdmin.fieldsets + (("DeskFlow", {"fields": ["tenant", "role"]}),)
    add_fieldsets = BaseUserAdmin.add_fieldsets + (("DeskFlow", {"fields": ["tenant", "role"]}),)
