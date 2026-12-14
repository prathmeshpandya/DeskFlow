"""Tickets and the SLA (service-level agreement) rules that set their deadlines.

An SLA is a promise to the customer company, e.g. "urgent tickets get a first response within
30 minutes and are resolved within 4 hours". Each tenant sets its own promises per priority.
When a ticket is created, its two deadlines are calculated from its tenant's SLA policy.
"""

from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.db.models import Max
from django.utils import timezone

from tenants.models import TenantScopedQuerySet


class TicketQuerySet(TenantScopedQuerySet):
    def visible_to(self, user):
        tickets = super().visible_to(user)  # already limited to the user's company
        if getattr(user, "tenant_id", None) is None:
            return tickets  # anonymous or platform user: already empty, so stop here
        if user.is_agent_or_admin:
            return tickets                    # agents and admins: every ticket of their company
        return tickets.filter(requester=user)  # requesters: only the tickets they opened


class Priority(models.TextChoices):
    LOW = "low", "Low"
    MEDIUM = "medium", "Medium"
    HIGH = "high", "High"
    URGENT = "urgent", "Urgent"


class SLAPolicy(models.Model):
    """How fast a tenant promises to react to, and resolve, tickets of one priority."""

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="sla_policies")
    priority = models.CharField(max_length=10, choices=Priority.choices)

    # Gives SLAPolicy.objects.visible_to(user) and .for_tenant(tenant).
    objects = TenantScopedQuerySet.as_manager()
    # PositiveIntegerField: the database rejects negative numbers.
    first_response_minutes = models.PositiveIntegerField()
    resolution_minutes = models.PositiveIntegerField()

    class Meta:
        verbose_name = "SLA policy"
        verbose_name_plural = "SLA policies"
        constraints = [
            # One policy per (tenant, priority): two "urgent" rules for one company would conflict.
            models.UniqueConstraint(fields=["tenant", "priority"], name="unique_sla_per_tenant_priority"),
        ]

    def clean(self):
        super().clean()
        if self.resolution_minutes is not None and self.first_response_minutes is not None \
                and self.resolution_minutes < self.first_response_minutes:
            raise ValidationError("Resolution time can't be shorter than first-response time.")

    def __str__(self) -> str:
        return f"{self.tenant} / {self.get_priority_display()}"  # get_..._display() gives the label


class Ticket(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        IN_PROGRESS = "in_progress", "In progress"
        WAITING = "waiting", "Waiting on requester"
        RESOLVED = "resolved", "Resolved"
        CLOSED = "closed", "Closed"

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="tickets")
    # A friendly number per company: Acme's tickets are #1, #2, ... and so are Globex's.
    # (The database's own `id` is global and would reveal how many tickets other companies have.)
    number = models.PositiveIntegerField(editable=False)

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN)
    priority = models.CharField(max_length=10, choices=Priority.choices, default=Priority.MEDIUM)

    # settings.AUTH_USER_MODEL = "accounts.User". Referring to it through settings is the
    # Django convention, so this app keeps working if the user model ever changes.
    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="requested_tickets"
    )
    # SET_NULL: if an agent's account is deleted, their tickets stay and become unassigned.
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="assigned_tickets",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)  # updated on every save

    # SLA deadlines, filled in when the ticket is created (empty if the tenant has no policy).
    first_response_due = models.DateTimeField(null=True, blank=True)
    resolution_due = models.DateTimeField(null=True, blank=True)
    # When those things actually happened (filled in by the API from Day 3).
    first_responded_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    # as_manager() turns the QuerySet class into Ticket.objects, so you can write
    # Ticket.objects.visible_to(user).filter(status="open").
    objects = TicketQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]  # newest first
        constraints = [
            models.UniqueConstraint(fields=["tenant", "number"], name="unique_ticket_number_per_tenant"),
        ]
        indexes = [
            # The ticket board (Day 5) asks "this tenant's tickets with status X" constantly;
            # an index makes that fast even with millions of rows.
            models.Index(fields=["tenant", "status"]),
        ]

    def clean(self):
        """A ticket's people must belong to the ticket's own company."""
        super().clean()
        for field in ("requester", "assignee"):
            user = getattr(self, field, None)
            if user is not None and self.tenant_id is not None and user.tenant_id != self.tenant_id:
                raise ValidationError({field: "This user belongs to a different tenant."})
        if self.assignee is not None and not self.assignee.is_agent_or_admin:
            raise ValidationError({"assignee": "Only agents and admins can be assigned tickets."})

    def save(self, *args, **kwargs):
        if self._state.adding:  # True only for a brand-new ticket, not for updates
            with transaction.atomic():
                self._assign_number()
                self._set_sla_deadlines()
                super().save(*args, **kwargs)
        else:
            super().save(*args, **kwargs)

    def _assign_number(self):
        # Two tickets created at the same moment for one tenant could both read "highest is 41"
        # and both take 42. select_for_update() locks the tenant's row until this transaction
        # ends, so the second request waits, then reads 42 and takes 43.
        from tenants.models import Tenant
        Tenant.objects.select_for_update().get(pk=self.tenant_id)
        highest = Ticket.objects.filter(tenant_id=self.tenant_id).aggregate(Max("number"))["number__max"]
        self.number = (highest or 0) + 1

    def _set_sla_deadlines(self):
        policy = SLAPolicy.objects.filter(tenant_id=self.tenant_id, priority=self.priority).first()
        if policy is None:
            return
        start = timezone.now()  # timezone-aware, in UTC (settings.USE_TZ = True)
        self.first_response_due = start + timedelta(minutes=policy.first_response_minutes)
        self.resolution_due = start + timedelta(minutes=policy.resolution_minutes)

    # ---- SLA timers ----------------------------------------------------------------------------

    def record_status_change(self, previous_status: str) -> None:
        """Keep resolved_at in step with the status. Called by the API after a status change."""
        done = {self.Status.RESOLVED, self.Status.CLOSED}
        if self.status in done and previous_status not in done:
            self.resolved_at = timezone.now()   # the resolution clock stops
        elif self.status not in done and previous_status in done:
            self.resolved_at = None             # reopened: the clock runs again

    def record_first_response(self) -> None:
        """Called when an agent posts the first public reply. Later replies don't move it."""
        if self.first_responded_at is None:
            self.first_responded_at = timezone.now()
            self.save(update_fields=["first_responded_at", "updated_at"])

    @staticmethod
    def _sla_state(due, done_at) -> str:
        if due is None:
            return SLAState.NO_SLA
        if done_at is not None:
            return SLAState.MET if done_at <= due else SLAState.BREACHED
        return SLAState.BREACHED if timezone.now() > due else SLAState.ON_TRACK

    @property
    def first_response_sla(self) -> str:
        return self._sla_state(self.first_response_due, self.first_responded_at)

    @property
    def resolution_sla(self) -> str:
        return self._sla_state(self.resolution_due, self.resolved_at)

    @property
    def is_resolution_overdue(self) -> bool:
        """Past the resolution deadline and still not resolved."""
        return self.resolved_at is None and self.resolution_sla == SLAState.BREACHED

    def __str__(self) -> str:
        return f"#{self.number} {self.title}"


class SLAState(models.TextChoices):
    """Where a ticket stands against one SLA deadline."""
    NO_SLA = "no_sla", "No SLA"          # the company has no policy for this priority
    ON_TRACK = "on_track", "On track"    # not done yet, deadline not passed
    MET = "met", "Met"                   # done before the deadline
    BREACHED = "breached", "Breached"    # done late, or still open past the deadline


class Comment(models.Model):
    """A reply on a ticket. Internal notes are for agents/admins only, never shown to requesters."""

    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="comments")
    body = models.TextField()
    is_internal = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]  # oldest first, like a conversation

    def __str__(self) -> str:
        return f"Comment by {self.author} on {self.ticket}"
