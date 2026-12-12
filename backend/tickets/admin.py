from django.contrib import admin

from .models import SLAPolicy, Ticket


@admin.register(SLAPolicy)
class SLAPolicyAdmin(admin.ModelAdmin):
    list_display = ["tenant", "priority", "first_response_minutes", "resolution_minutes"]
    list_filter = ["tenant", "priority"]


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ["number", "title", "tenant", "status", "priority", "assignee", "resolution_due"]
    list_filter = ["tenant", "status", "priority"]
    search_fields = ["title", "description"]
    # Calculated by Ticket.save(), so shown but not editable.
    readonly_fields = ["number", "first_response_due", "resolution_due", "created_at", "updated_at"]
    # Load related tenant/user rows in the same query instead of one query per row.
    list_select_related = ["tenant", "assignee"]
