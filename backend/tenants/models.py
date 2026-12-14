"""A tenant is one customer company using DeskFlow.

DeskFlow is multi-tenant: one app and one database serve many companies. Every row that
belongs to a company (users, tickets, SLA policies) points to its Tenant, and from Day 2 every
query is filtered by the logged-in user's tenant, so a company only ever sees its own data.
"""

from django.db import models


class TenantScopedQuerySet(models.QuerySet):
    """Base for every model that belongs to a tenant (it must have a `tenant` field).

    The rule for the whole project: code that serves a user never starts from
    Model.objects.all(); it starts from Model.objects.visible_to(user).
    """

    def for_tenant(self, tenant):
        return self.filter(tenant=tenant)

    def visible_to(self, user):
        """Rows this user may see. Subclasses narrow it further by role (see TicketQuerySet)."""
        # Anonymous visitors and platform superusers (tenant=None) see no tenant data at all.
        # Returning none() instead of raising keeps callers simple: they just get an empty list.
        if not getattr(user, "is_authenticated", False) or getattr(user, "tenant_id", None) is None:
            return self.none()
        return self.filter(tenant_id=user.tenant_id)


class Tenant(models.Model):
    name = models.CharField(max_length=200)
    # slug: a short, URL-safe id such as "acme". unique=True makes the database itself refuse
    # a second tenant with the same slug, even if two requests arrive at the same moment.
    slug = models.SlugField(max_length=50, unique=True)
    # Deactivate instead of deleting, so a company's history isn't lost.
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)  # set once, when the row is created

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        # What the admin and the shell show for this object, e.g. "Acme Corp".
        return self.name
