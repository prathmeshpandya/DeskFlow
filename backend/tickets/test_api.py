"""API tests: real HTTP requests through Django REST Framework's test client.

client_for(user) logs a user in with force_authenticate (skips the password step), except in
the JWT tests at the top, which go through the real login endpoint.
"""

from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from tickets.models import Comment, SLAPolicy, Ticket


@pytest.fixture
def client_for():
    def make(user):
        client = APIClient()
        client.force_authenticate(user=user)
        return client
    return make


def numbers(response):
    return sorted(ticket["number"] for ticket in response.json()["results"])


# ---- Logging in with JWT ------------------------------------------------------------------------

def test_login_returns_tokens_that_work(people, tickets):
    client = APIClient()
    response = client.post("/api/auth/token/", {"username": "alice", "password": "test-pass"})
    assert response.status_code == 200
    access = response.json()["access"]
    assert "refresh" in response.json()

    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    me = client.get("/api/me/").json()
    assert me["username"] == "alice" and me["role"] == "requester" and me["tenant"]["slug"] == "acme"


def test_wrong_password_and_missing_token_are_rejected(people):
    assert APIClient().post("/api/auth/token/", {"username": "alice", "password": "nope"}).status_code == 401
    assert APIClient().get("/api/tickets/").status_code == 401


# ---- Listing and reading: isolation through the API ---------------------------------------------

def test_list_is_scoped_by_company_and_role(client_for, people, tickets):
    assert numbers(client_for(people["alice"]).get("/api/tickets/")) == [1, 2]
    assert numbers(client_for(people["acme_agent"]).get("/api/tickets/")) == [1, 2, 3]
    assert numbers(client_for(people["globex_agent"]).get("/api/tickets/")) == [1]


def test_other_companys_ticket_is_not_found_not_forbidden(client_for, people, tickets):
    # Globex has a ticket #1 too, but Globex's agent asking for /tickets/3/ gets 404:
    # the API doesn't even reveal that Acme's #3 exists.
    assert client_for(people["globex_agent"]).get("/api/tickets/3/").status_code == 404
    assert client_for(people["alice"]).get("/api/tickets/3/").status_code == 404  # Bob's ticket


def test_platform_superuser_has_no_api_access(client_for, people, tickets):
    assert client_for(people["platform"]).get("/api/tickets/").status_code == 403


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("status=open", [1, 2, 3]),
        ("priority=urgent", [3]),
        ("assignee=me", [3]),
        ("assignee=none", [1, 2]),
        ("search=vpn", [1]),
    ],
)
def test_filters(client_for, people, tickets, query, expected):
    assert numbers(client_for(people["acme_agent"]).get(f"/api/tickets/?{query}")) == expected


# ---- Creating -----------------------------------------------------------------------------------

def test_requester_creates_ticket_in_own_company(client_for, people, tickets, globex):
    response = client_for(people["alice"]).post(
        "/api/tickets/", {"title": "Monitor flickers", "priority": "urgent", "tenant": globex.pk}
    )
    assert response.status_code == 201
    body = response.json()
    assert body["number"] == 4                       # Acme's next number
    assert body["requester"]["username"] == "alice"  # taken from the login
    assert body["first_response_sla"] == "on_track"  # Acme has an urgent policy
    assert Ticket.objects.get(tenant__slug="acme", number=4)  # the "tenant" field was ignored


def test_requester_cannot_set_status_or_assignee_on_create(client_for, people, tickets):
    response = client_for(people["alice"]).post(
        "/api/tickets/", {"title": "x", "status": "resolved"}, format="json"
    )
    assert response.status_code == 403


# ---- Updating: field rules ----------------------------------------------------------------------

def test_requester_can_edit_title_but_not_priority(client_for, people, tickets):
    client = client_for(people["alice"])
    assert client.patch("/api/tickets/1/", {"title": "VPN down again"}).status_code == 200
    response = client.patch("/api/tickets/1/", {"title": "x", "priority": "urgent"})
    assert response.status_code == 403
    assert "priority" in response.json()["detail"]
    assert Ticket.objects.get(tenant__slug="acme", number=1).title == "VPN down again"  # nothing applied


def test_agent_assigns_and_changes_status(client_for, people, tickets):
    client = client_for(people["acme_agent"])
    response = client.patch("/api/tickets/1/", {"assignee_id": people["acme_admin"].pk, "status": "in_progress"})
    assert response.status_code == 200
    assert response.json()["assignee"]["username"] == "acme_admin"


@pytest.mark.parametrize("bad_user", ["bob", "globex_agent"])
def test_cannot_assign_requester_or_other_company(client_for, people, tickets, bad_user):
    response = client_for(people["acme_agent"]).patch("/api/tickets/1/", {"assignee_id": people[bad_user].pk})
    assert response.status_code == 400


def test_no_delete_and_no_put(client_for, people, tickets):
    client = client_for(people["acme_admin"])
    assert client.delete("/api/tickets/1/").status_code == 405  # 405 = method not allowed
    assert client.put("/api/tickets/1/", {"title": "x"}).status_code == 405


# ---- SLA timers ---------------------------------------------------------------------------------

def test_resolving_stops_the_clock_and_reopening_restarts_it(client_for, people, tickets):
    client = client_for(people["acme_agent"])
    resolved = client.patch("/api/tickets/3/", {"status": "resolved"}).json()
    assert resolved["resolved_at"] is not None
    assert resolved["resolution_sla"] == "met"

    reopened = client.patch("/api/tickets/3/", {"status": "open"}).json()
    assert reopened["resolved_at"] is None
    assert reopened["resolution_sla"] == "on_track"


def test_open_ticket_past_deadline_is_breached(client_for, people, tickets):
    Ticket.objects.filter(pk=tickets["bob_1"].pk).update(resolution_due=timezone.now() - timedelta(minutes=1))
    assert client_for(people["acme_agent"]).get("/api/tickets/3/").json()["resolution_sla"] == "breached"


def test_ticket_without_policy_shows_no_sla(client_for, people, tickets):
    assert client_for(people["alice"]).get("/api/tickets/1/").json()["resolution_sla"] == "no_sla"


# ---- Comments -----------------------------------------------------------------------------------

def test_first_public_staff_reply_sets_first_response(client_for, people, tickets):
    agent = client_for(people["acme_agent"])
    agent.post("/api/tickets/3/comments/", {"body": "Internal: checking", "is_internal": True})
    assert Ticket.objects.get(pk=tickets["bob_1"].pk).first_responded_at is None  # notes don't count

    agent.post("/api/tickets/3/comments/", {"body": "On it!"})
    first = Ticket.objects.get(pk=tickets["bob_1"].pk).first_responded_at
    assert first is not None

    agent.post("/api/tickets/3/comments/", {"body": "Still on it"})
    assert Ticket.objects.get(pk=tickets["bob_1"].pk).first_responded_at == first  # unchanged


def test_requester_reply_does_not_count_as_first_response(client_for, people, tickets):
    client_for(people["alice"]).post("/api/tickets/1/comments/", {"body": "Any news?"})
    assert Ticket.objects.get(pk=tickets["alice_1"].pk).first_responded_at is None


def test_requesters_never_see_internal_notes(client_for, people, tickets):
    ticket = tickets["bob_1"]
    Comment.objects.create(ticket=ticket, author=people["acme_agent"], body="public")
    Comment.objects.create(ticket=ticket, author=people["acme_agent"], body="secret", is_internal=True)

    bob_view = client_for(people["bob"]).get("/api/tickets/3/comments/").json()["results"]
    agent_view = client_for(people["acme_agent"]).get("/api/tickets/3/comments/").json()["results"]
    assert [c["body"] for c in bob_view] == ["public"]
    assert [c["body"] for c in agent_view] == ["public", "secret"]


def test_requester_cannot_write_internal_note_or_comment_on_others(client_for, people, tickets):
    alice = client_for(people["alice"])
    assert alice.post("/api/tickets/1/comments/", {"body": "x", "is_internal": True}).status_code == 403
    assert alice.post("/api/tickets/3/comments/", {"body": "x"}).status_code == 404  # Bob's ticket


# ---- Users and SLA policies ---------------------------------------------------------------------

def test_user_list_is_staff_only_and_scoped(client_for, people):
    assert client_for(people["alice"]).get("/api/users/").status_code == 403
    usernames = {u["username"] for u in client_for(people["acme_agent"]).get("/api/users/").json()["results"]}
    assert usernames == {"acme_admin", "acme_agent", "alice", "bob"}


def test_sla_policies_agents_read_admins_write(client_for, people, tickets):
    assert client_for(people["acme_agent"]).get("/api/sla-policies/").status_code == 200
    assert client_for(people["alice"]).get("/api/sla-policies/").status_code == 403

    new_policy = {"priority": "high", "first_response_minutes": 60, "resolution_minutes": 480}
    assert client_for(people["acme_agent"]).post("/api/sla-policies/", new_policy).status_code == 403
    admin = client_for(people["acme_admin"])
    assert admin.post("/api/sla-policies/", new_policy).status_code == 201
    assert SLAPolicy.objects.get(priority="high").tenant.slug == "acme"


def test_sla_policy_validation(client_for, people, tickets):
    admin = client_for(people["acme_admin"])
    duplicate = {"priority": "urgent", "first_response_minutes": 10, "resolution_minutes": 60}
    assert admin.post("/api/sla-policies/", duplicate).status_code == 400  # Acme already has urgent
    backwards = {"priority": "low", "first_response_minutes": 600, "resolution_minutes": 60}
    assert admin.post("/api/sla-policies/", backwards).status_code == 400


def test_api_docs_page_loads(client_for, people):
    assert APIClient().get("/api/schema/").status_code == 200  # public, describes the API


# ---- Live updates: /api/tickets/changes/ -------------------------------------------------------

def test_changes_version_moves_only_on_visible_changes(client_for, people, tickets):
    def version(username):
        return client_for(people[username]).get("/api/tickets/changes/").json()["version"]

    alice_before, globex_before = version("alice"), version("globex_agent")

    # An internal note on Alice's ticket: news for staff, not for Alice.
    staff_before = version("acme_agent")
    Comment.objects.create(ticket=tickets["alice_1"], author=people["acme_agent"], body="x", is_internal=True)
    assert version("alice") == alice_before
    assert version("acme_agent") != staff_before

    # A public reply on Alice's ticket: news for Alice, but never for another company.
    Comment.objects.create(ticket=tickets["alice_1"], author=people["acme_agent"], body="hi")
    assert version("alice") != alice_before
    assert version("globex_agent") == globex_before


def test_changes_requires_tenant_login(client_for, people):
    assert APIClient().get("/api/tickets/changes/").status_code == 401
    assert client_for(people["platform"]).get("/api/tickets/changes/").status_code == 403


@pytest.mark.django_db
def test_health_is_public_and_checks_the_database():
    response = APIClient().get("/api/health/")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
