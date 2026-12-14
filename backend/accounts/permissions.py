"""Who may do what. Every rule lives here, so the API (Day 3) and the tests use the same code.

Two layers:
  1. Plain functions (can_view_ticket, ...) hold the rules. They take a user and an object and
     return True/False, which makes them easy to test and to reuse anywhere.
  2. DRF permission classes at the bottom wrap those functions for the API views.

Visibility itself (which rows exist for a user) comes from Model.objects.visible_to(user).
These rules decide what the user may DO with the rows they can see.
"""

from rest_framework.permissions import SAFE_METHODS, BasePermission

from accounts.models import User

# Which ticket fields each role may change on an existing ticket.
REQUESTER_EDITABLE = {"title", "description"}
STAFF_EDITABLE = {"title", "description", "status", "priority", "assignee"}


def is_tenant_member(user) -> bool:
    """A logged-in user who belongs to a company. Platform superusers have no tenant, so
    they are kept out of the tenant API entirely (they use the Django admin instead)."""
    return bool(getattr(user, "is_authenticated", False) and getattr(user, "tenant_id", None))


def same_tenant(user, obj) -> bool:
    return is_tenant_member(user) and obj.tenant_id == user.tenant_id


def can_view_ticket(user, ticket) -> bool:
    if not same_tenant(user, ticket):
        return False
    return user.is_agent_or_admin or ticket.requester_id == user.pk


def editable_ticket_fields(user, ticket) -> set[str]:
    """The fields this user may change on this ticket (empty set = read-only)."""
    if not can_view_ticket(user, ticket):
        return set()
    return STAFF_EDITABLE if user.is_agent_or_admin else REQUESTER_EDITABLE


def can_edit_ticket(user, ticket, changed_fields) -> bool:
    """True only if EVERY changed field is allowed. One forbidden field rejects the whole change."""
    return set(changed_fields) <= editable_ticket_fields(user, ticket)


def can_assign_to(user, ticket, assignee) -> bool:
    """Agents/admins may assign a ticket to an agent or admin of the same company."""
    return (
        "assignee" in editable_ticket_fields(user, ticket)
        and assignee.tenant_id == ticket.tenant_id
        and assignee.is_agent_or_admin
    )


def can_comment(user, ticket, is_internal: bool) -> bool:
    """Anyone who can see the ticket may reply; only agents/admins may write internal notes."""
    if not can_view_ticket(user, ticket):
        return False
    return user.is_agent_or_admin or not is_internal


def is_staff_member(user) -> bool:
    """An agent or admin of a company (not a requester, not a platform superuser)."""
    return is_tenant_member(user) and user.is_agent_or_admin


def is_tenant_admin(user) -> bool:
    """Manages the company's users and SLA policies."""
    return is_tenant_member(user) and user.role == User.Role.ADMIN


# ---- DRF permission classes (used by the API views from Day 3) ---------------------------------
# has_permission runs for every request; has_object_permission runs when a view loads one object.

class IsTenantMember(BasePermission):
    message = "You must be logged in as a member of a company."

    def has_permission(self, request, view):
        return is_tenant_member(request.user)

    def has_object_permission(self, request, view, obj):
        return same_tenant(request.user, obj)


class IsTenantAdmin(IsTenantMember):
    message = "Only your company's admins can do this."

    def has_permission(self, request, view):
        return is_tenant_admin(request.user)


class TicketPermission(IsTenantMember):
    """Read: anyone who can see the ticket. Write: checked field by field in the view, with
    can_edit_ticket(), because the allowed fields depend on the role."""

    def has_object_permission(self, request, view, obj):
        if not can_view_ticket(request.user, obj):
            return False
        if request.method in SAFE_METHODS:  # GET, HEAD, OPTIONS: reading only
            return True
        return bool(editable_ticket_fields(request.user, obj))


class IsAgentOrAdmin(IsTenantMember):
    message = "Only agents and admins can do this."

    def has_permission(self, request, view):
        return is_staff_member(request.user)


class SLAPolicyPermission(IsTenantMember):
    """Agents and admins may read SLA policies; only admins may change them."""

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return is_staff_member(request.user)
        return is_tenant_admin(request.user)
