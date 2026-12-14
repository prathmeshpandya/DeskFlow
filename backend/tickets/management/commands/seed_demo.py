"""Fill the database with two demo companies, their users, SLA policies and tickets.

    uv run python manage.py seed_demo            # create the demo data (safe to run again)
    uv run python manage.py seed_demo --reset    # delete the demo companies first, then create

Every demo user's password is DEMO_PASSWORD below. Local development only: the command refuses
to run when DEBUG is off, so it can never create these accounts on a real server.

Any file in <app>/management/commands/ becomes a `manage.py` command named after the file.
"""

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import User
from tenants.models import Tenant
from tickets.models import Comment, Priority, SLAPolicy, Ticket

DEMO_PASSWORD = "deskflow-demo"

# Minutes: (first response, resolution) per priority. Globex pays for a faster plan.
SLA_PLANS = {
    "acme": {"urgent": (30, 240), "high": (60, 480), "medium": (240, 1440), "low": (480, 4320)},
    "globex": {"urgent": (15, 120), "high": (30, 240), "medium": (120, 720), "low": (240, 2880)},
}

TENANTS = {
    "acme": {
        "name": "Acme Corp",
        "users": [("acme-admin", "admin"), ("acme-agent-1", "agent"), ("acme-agent-2", "agent"),
                  ("acme-alice", "requester"), ("acme-bob", "requester")],
        "tickets": [
            ("VPN disconnects every 10 minutes", "urgent", "in_progress", "acme-alice", "acme-agent-1"),
            ("Laptop won't boot after update", "high", "open", "acme-bob", None),
            ("Need access to the finance share", "medium", "waiting", "acme-alice", "acme-agent-2"),
            ("Printer on 3rd floor jams", "low", "open", "acme-bob", None),
            ("Reset my MFA device", "high", "resolved", "acme-alice", "acme-agent-1"),
        ],
    },
    "globex": {
        "name": "Globex Industries",
        "users": [("globex-admin", "admin"), ("globex-agent-1", "agent"),
                  ("globex-carol", "requester"), ("globex-dave", "requester")],
        "tickets": [
            ("Email not syncing on phone", "medium", "open", "globex-carol", "globex-agent-1"),
            ("New hire needs a laptop", "low", "open", "globex-dave", None),
            ("Shared drive is read-only", "urgent", "in_progress", "globex-carol", "globex-agent-1"),
        ],
    },
}


class Command(BaseCommand):
    help = "Create demo tenants, users, SLA policies and tickets (development only)."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete the demo tenants first.")

    @transaction.atomic  # all or nothing: an error halfway leaves the database unchanged
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_demo only runs with DJANGO_DEBUG=true.")

        if options["reset"]:
            self._reset()

        for slug, spec in TENANTS.items():
            tenant, _ = Tenant.objects.get_or_create(slug=slug, defaults={"name": spec["name"]})

            for priority, (respond, resolve) in SLA_PLANS[slug].items():
                SLAPolicy.objects.update_or_create(
                    tenant=tenant, priority=priority,
                    defaults={"first_response_minutes": respond, "resolution_minutes": resolve},
                )

            users = {username: self._user(username, tenant, role) for username, role in spec["users"]}

            if tenant.tickets.exists():
                continue  # already seeded: don't create duplicates
            for title, priority, status, requester, assignee in spec["tickets"]:
                ticket = Ticket(
                    tenant=tenant, title=title, priority=Priority(priority), status=status,
                    requester=users[requester], assignee=users.get(assignee),
                    description=f"Demo ticket: {title.lower()}.",
                )
                ticket.record_status_change(previous_status=Ticket.Status.OPEN)  # resolved -> resolved_at
                ticket.save()
                if ticket.assignee:  # assigned tickets get a public reply and an internal note
                    Comment.objects.create(ticket=ticket, author=ticket.assignee,
                                           body="Thanks, I'm looking into it.")
                    ticket.record_first_response()
                    Comment.objects.create(ticket=ticket, author=ticket.assignee, is_internal=True,
                                           body="Checked the logs, likely a config issue.")

        self._user("platform-admin", None, User.Role.ADMIN, superuser=True)

        self.stdout.write(self.style.SUCCESS(
            f"Demo data ready: {Tenant.objects.count()} tenants, {User.objects.count()} users, "
            f"{Ticket.objects.count()} tickets. Every demo password is '{DEMO_PASSWORD}'."
        ))

    def _user(self, username, tenant, role, superuser=False) -> User:
        user, created = User.objects.get_or_create(
            username=username,
            defaults={"tenant": tenant, "role": role, "email": f"{username}@example.com",
                      "is_staff": superuser, "is_superuser": superuser},
        )
        if created:
            user.set_password(DEMO_PASSWORD)  # stores a salted hash, never the password itself
            user.save()
        return user

    def _reset(self):
        demo = Tenant.objects.filter(slug__in=TENANTS)
        Ticket.objects.filter(tenant__in=demo).delete()  # tickets first: they PROTECT their users
        User.objects.filter(tenant__in=demo).delete()
        User.objects.filter(username="platform-admin").delete()
        demo.delete()
        self.stdout.write("Deleted the demo tenants.")
