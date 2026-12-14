"""Tests for the role rules in accounts/permissions.py (what each user may DO)."""

from types import SimpleNamespace

import pytest

from accounts import permissions as perms
from accounts.models import User


# ---- Who may change which ticket fields ---------------------------------------------------------

def test_requester_may_edit_only_title_and_description_of_own_ticket(people, tickets):
    alice, ticket = people["alice"], tickets["alice_1"]
    assert perms.can_edit_ticket(alice, ticket, ["title", "description"])
    for field in ("status", "priority", "assignee"):
        assert not perms.can_edit_ticket(alice, ticket, [field]), field


def test_one_forbidden_field_rejects_the_whole_change(people, tickets):
    assert not perms.can_edit_ticket(people["alice"], tickets["alice_1"], ["title", "priority"])


def test_requester_cannot_touch_someone_elses_ticket(people, tickets):
    assert not perms.can_view_ticket(people["alice"], tickets["bob_1"])
    assert perms.editable_ticket_fields(people["alice"], tickets["bob_1"]) == set()


@pytest.mark.parametrize("username", ["acme_agent", "acme_admin"])
def test_staff_may_change_status_priority_and_assignee(people, tickets, username):
    assert perms.can_edit_ticket(people[username], tickets["alice_1"], ["status", "priority", "assignee"])


@pytest.mark.parametrize("username", ["globex_agent", "platform"])
def test_outsiders_get_no_access_to_acme_tickets(people, tickets, username):
    ticket = tickets["alice_1"]
    assert not perms.can_view_ticket(people[username], ticket)
    assert perms.editable_ticket_fields(people[username], ticket) == set()


# ---- Assigning ----------------------------------------------------------------------------------

def test_agent_can_assign_to_colleague_agent_or_admin(people, tickets):
    ticket = tickets["alice_1"]
    assert perms.can_assign_to(people["acme_agent"], ticket, people["acme_admin"])
    assert perms.can_assign_to(people["acme_agent"], ticket, people["acme_agent"])


def test_cannot_assign_to_requester_or_other_company(people, tickets):
    ticket = tickets["alice_1"]
    assert not perms.can_assign_to(people["acme_agent"], ticket, people["bob"])
    assert not perms.can_assign_to(people["acme_agent"], ticket, people["globex_agent"])
    assert not perms.can_assign_to(people["alice"], ticket, people["acme_agent"])  # requesters can't assign


# ---- Admin-only actions and user visibility -----------------------------------------------------

def test_only_company_admins_manage_users_and_sla(people):
    assert perms.is_tenant_admin(people["acme_admin"])
    for username in ("acme_agent", "alice", "platform"):
        assert not perms.is_tenant_admin(people[username]), username


def test_user_lists_are_scoped(people):
    acme_staff_view = {u.username for u in User.objects.visible_to(people["acme_agent"])}
    assert acme_staff_view == {"acme_admin", "acme_agent", "alice", "bob"}
    assert [u.username for u in User.objects.visible_to(people["alice"])] == ["alice"]
    assert User.objects.visible_to(people["platform"]).count() == 0


# ---- DRF permission classes (what the API will use on Day 3) ------------------------------------

def request_as(user, method="GET"):
    # The permission classes only read request.user and request.method, so a stand-in will do.
    return SimpleNamespace(user=user, method=method)


def test_ticket_permission_class(people, tickets):
    check = perms.TicketPermission()
    ticket = tickets["alice_1"]
    assert check.has_permission(request_as(people["alice"]), view=None)
    assert check.has_object_permission(request_as(people["alice"]), None, ticket)
    assert check.has_object_permission(request_as(people["alice"], "PATCH"), None, ticket)
    assert not check.has_object_permission(request_as(people["bob"]), None, ticket)
    assert not check.has_permission(request_as(people["platform"]), view=None)


def test_admin_permission_class(people):
    check = perms.IsTenantAdmin()
    assert check.has_permission(request_as(people["acme_admin"]), view=None)
    assert not check.has_permission(request_as(people["acme_agent"]), view=None)
