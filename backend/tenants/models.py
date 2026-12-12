"""A tenant is one customer company using DeskFlow.

DeskFlow is multi-tenant: one app and one database serve many companies. Every row that
belongs to a company (users, tickets, SLA policies) points to its Tenant, and from Day 2 every
query is filtered by the logged-in user's tenant, so a company only ever sees its own data.
"""

from django.db import models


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
