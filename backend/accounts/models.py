"""DeskFlow's user model: Django's standard user, plus the company it belongs to and its role."""

from django.contrib.auth.models import AbstractUser, UserManager
from django.core.exceptions import ValidationError
from django.db import models


class TenantUserManager(UserManager):
    """Django's UserManager (create_user, create_superuser) plus tenant scoping."""

    def visible_to(self, user):
        if not getattr(user, "is_authenticated", False) or user.tenant_id is None:
            return self.none()
        if user.is_agent_or_admin:
            return self.filter(tenant_id=user.tenant_id)  # colleagues, e.g. to pick an assignee
        return self.filter(pk=user.pk)                    # requesters only see themselves


class User(AbstractUser):
    """AbstractUser already gives username, password (hashed), email, first/last name,
    is_staff, is_superuser, last_login, ... We only add what DeskFlow needs."""

    class Role(models.TextChoices):
        # Stored value in the database  /  label shown to people
        ADMIN = "admin", "Admin"              # manages the company's users and SLA settings
        AGENT = "agent", "Agent"              # IT staff: works on tickets
        REQUESTER = "requester", "Requester"  # employee: opens tickets and follows their own

    # PROTECT: a tenant that still has users can't be deleted by accident.
    # null=True only for platform superusers (DeskFlow's own staff), who belong to no company.
    tenant = models.ForeignKey(
        "tenants.Tenant",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="users",  # lets you write tenant.users.all()
    )
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.REQUESTER)

    objects = TenantUserManager()

    def clean(self):
        """Extra validation, run by the admin and by forms (not by plain .save())."""
        super().clean()
        if self.tenant is None and not self.is_superuser:
            raise ValidationError({"tenant": "Every user except platform superusers needs a tenant."})

    @property
    def is_agent_or_admin(self) -> bool:
        """Agents and admins can see all of their company's tickets; requesters only their own."""
        return self.role in (self.Role.AGENT, self.Role.ADMIN)

    def __str__(self) -> str:
        return f"{self.username} ({self.tenant or 'platform'})"
