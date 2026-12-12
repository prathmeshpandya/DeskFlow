from django.contrib import admin

from .models import Tenant


@admin.register(Tenant)  # show Tenant in the admin site at /admin/
class TenantAdmin(admin.ModelAdmin):
    list_display = ["name", "slug", "is_active", "created_at"]  # columns in the list page
    search_fields = ["name", "slug"]
    prepopulated_fields = {"slug": ["name"]}  # typing "Acme Corp" fills slug with "acme-corp"
