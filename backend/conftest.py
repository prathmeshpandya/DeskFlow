"""Shared test data. pytest gives these fixtures to any test that names them as arguments.

Each test gets a fresh, empty test database (pytest-django creates `test_deskflow` in the same
PostgreSQL and rolls back every change after each test), so tests can't affect each other or
your demo data.
"""

import pytest

from accounts.models import User
from tenants.models import Tenant
from tickets.models import SLAPolicy, Ticket


@pytest.fixture(autouse=True)
def fast_password_hashing(settings):
    """Real password hashing is deliberately slow (to resist guessing), which made the tests
    take 3 minutes. Tests use a fast, insecure hasher instead; the app itself is unchanged.
    autouse=True: applies to every test without being named."""
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


@pytest.fixture
def acme(db):  # `db` is pytest-django's fixture that allows database access
    return Tenant.objects.create(name="Acme Corp", slug="acme")


@pytest.fixture
def globex(db):
    return Tenant.objects.create(name="Globex Industries", slug="globex")


def make_user(username, tenant, role):
    return User.objects.create_user(
        username=username, password="test-pass", tenant=tenant, role=role, email=f"{username}@example.com",
    )


@pytest.fixture
def people(acme, globex):
    """Two companies, each with an admin, an agent and two requesters, plus a platform superuser."""
    users = {
        "acme_admin": make_user("acme_admin", acme, User.Role.ADMIN),
        "acme_agent": make_user("acme_agent", acme, User.Role.AGENT),
        "alice": make_user("alice", acme, User.Role.REQUESTER),
        "bob": make_user("bob", acme, User.Role.REQUESTER),
        "globex_agent": make_user("globex_agent", globex, User.Role.AGENT),
        "carol": make_user("carol", globex, User.Role.REQUESTER),
    }
    users["platform"] = User.objects.create_superuser(username="platform", password="test-pass")
    return users


@pytest.fixture
def tickets(people, acme, globex):
    """Alice has 2 tickets, Bob 1 (all Acme), Carol 1 (Globex)."""
    SLAPolicy.objects.create(tenant=acme, priority="urgent", first_response_minutes=30, resolution_minutes=240)
    return {
        "alice_1": Ticket.objects.create(tenant=acme, title="VPN down", requester=people["alice"]),
        "alice_2": Ticket.objects.create(tenant=acme, title="Need Excel", requester=people["alice"]),
        "bob_1": Ticket.objects.create(tenant=acme, title="Printer jam", requester=people["bob"],
                                       priority="urgent", assignee=people["acme_agent"]),
        "carol_1": Ticket.objects.create(tenant=globex, title="Email sync", requester=people["carol"]),
    }
