"""Tests for tenant isolation (who SEES which tickets) and for the Ticket model's own rules."""

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from tickets.models import SLAPolicy, Ticket


def titles(queryset):
    return sorted(ticket.title for ticket in queryset)


# ---- Isolation: Ticket.objects.visible_to(user) ------------------------------------------------

def test_requester_sees_only_own_tickets(people, tickets):
    assert titles(Ticket.objects.visible_to(people["alice"])) == ["Need Excel", "VPN down"]
    assert titles(Ticket.objects.visible_to(people["bob"])) == ["Printer jam"]


@pytest.mark.parametrize("username", ["acme_agent", "acme_admin"])
def test_agents_and_admins_see_all_tickets_of_their_company_only(people, tickets, username):
    visible = Ticket.objects.visible_to(people[username])
    assert titles(visible) == ["Need Excel", "Printer jam", "VPN down"]
    assert "Email sync" not in titles(visible)  # Globex's ticket never leaks into Acme


def test_other_company_sees_none_of_acmes_tickets(people, tickets):
    visible = Ticket.objects.visible_to(people["globex_agent"])
    assert titles(visible) == ["Email sync"]


def test_platform_superuser_and_anonymous_see_nothing(people, tickets):
    from django.contrib.auth.models import AnonymousUser

    assert Ticket.objects.visible_to(people["platform"]).count() == 0
    assert Ticket.objects.visible_to(AnonymousUser()).count() == 0


def test_visible_to_cannot_be_escaped_by_later_filters(people, tickets):
    # Filtering further by Globex's tenant still returns nothing for an Acme agent:
    # filters only ever narrow a queryset, they never widen it.
    globex_ticket = tickets["carol_1"]
    leaked = Ticket.objects.visible_to(people["acme_agent"]).filter(tenant=globex_ticket.tenant)
    assert leaked.count() == 0


def test_sla_policies_are_scoped_too(people, tickets, globex):
    SLAPolicy.objects.create(tenant=globex, priority="urgent", first_response_minutes=15, resolution_minutes=120)
    acme_view = SLAPolicy.objects.visible_to(people["acme_admin"])
    assert [p.first_response_minutes for p in acme_view] == [30]


# ---- Ticket model rules (from Day 1) ------------------------------------------------------------

def test_ticket_numbers_start_at_one_per_company(tickets):
    assert [tickets[k].number for k in ("alice_1", "alice_2", "bob_1")] == [1, 2, 3]
    assert tickets["carol_1"].number == 1  # Globex counts separately


def test_sla_deadlines_come_from_the_companys_policy(tickets):
    ticket = tickets["bob_1"]  # urgent, and Acme has an urgent policy: 30 min / 240 min
    assert (ticket.first_response_due - ticket.created_at).total_seconds() == pytest.approx(30 * 60, abs=5)
    assert (ticket.resolution_due - ticket.created_at).total_seconds() == pytest.approx(240 * 60, abs=5)
    assert tickets["alice_1"].resolution_due is None  # medium: Acme has no medium policy here


def test_assignee_from_another_company_is_rejected(people, tickets):
    ticket = tickets["alice_1"]
    ticket.assignee = people["globex_agent"]
    with pytest.raises(ValidationError, match="different tenant"):
        ticket.full_clean()


def test_requester_cannot_be_assignee(people, tickets):
    ticket = tickets["alice_1"]
    ticket.assignee = people["bob"]
    with pytest.raises(ValidationError, match="Only agents and admins"):
        ticket.full_clean()


def test_database_rejects_duplicate_ticket_number(tickets, acme):
    # Even code that bypasses save()'s numbering can't create a second Acme #1.
    with pytest.raises(IntegrityError), transaction.atomic():
        Ticket.objects.bulk_create([Ticket(tenant=acme, number=1, title="dup", requester=tickets["alice_1"].requester)])
