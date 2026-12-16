"""Email notification tests.

Two pytest-django fixtures make this work:
  - mailoutbox: during tests Django doesn't really send email; it collects every message in this
    list instead, so we can check who got what.
  - django_capture_on_commit_callbacks: each test runs inside a transaction that is rolled back
    at the end, so "after commit" never happens on its own. This runs those callbacks for us.
"""

import pytest
from rest_framework.test import APIClient


@pytest.fixture
def act(people, tickets, django_capture_on_commit_callbacks):
    """act("alice").post(url, data): a request as that user, with after-commit emails sent."""
    class Actor:
        def __init__(self, username):
            self.client = APIClient()
            self.client.force_authenticate(people[username])

        def post(self, url, data):
            with django_capture_on_commit_callbacks(execute=True):
                return self.client.post(url, data, format="json")

        def patch(self, url, data):
            with django_capture_on_commit_callbacks(execute=True):
                return self.client.patch(url, data, format="json")

    return Actor


def recipients(mailoutbox):
    return sorted(address for message in mailoutbox for address in message.to)


def test_new_ticket_emails_company_staff_and_confirms_to_requester(act, mailoutbox):
    act("alice").post("/api/tickets/", {"title": "Laptop fan is loud", "description": "Since Monday."})

    assert recipients(mailoutbox) == [
        "acme_admin@example.com", "acme_agent@example.com",  # staff of Acme, not Globex
        "alice@example.com",                                 # confirmation
    ]
    staff_email = next(m for m in mailoutbox if m.to == ["acme_agent@example.com"])
    assert staff_email.subject == "[DeskFlow #4] New ticket: Laptop fan is loud"
    assert "Since Monday." in staff_email.body
    assert "http://localhost:3000/tickets/4" in staff_email.body
    # Every email has an HTML version too.
    assert staff_email.alternatives[0].mimetype == "text/html"


def test_agent_reply_emails_the_requester_only(act, mailoutbox):
    act("acme_agent").post("/api/tickets/1/comments/", {"body": "Can you restart the VPN client?"})
    assert recipients(mailoutbox) == ["alice@example.com"]
    assert "Can you restart the VPN client?" in mailoutbox[0].body


def test_internal_note_sends_no_email(act, mailoutbox):
    act("acme_agent").post("/api/tickets/1/comments/", {"body": "Probably the firewall", "is_internal": True})
    assert mailoutbox == []


def test_requester_reply_goes_to_assignee_or_all_staff(act, mailoutbox):
    act("bob").post("/api/tickets/3/comments/", {"body": "Still jammed"})  # #3 is assigned to acme_agent
    assert recipients(mailoutbox) == ["acme_agent@example.com"]

    mailoutbox.clear()
    act("alice").post("/api/tickets/1/comments/", {"body": "Any update?"})  # #1 is unassigned
    assert recipients(mailoutbox) == ["acme_admin@example.com", "acme_agent@example.com"]


def test_assignment_emails_the_new_assignee_but_not_self_assignment(act, people, mailoutbox):
    act("acme_agent").patch("/api/tickets/1/", {"assignee_id": people["acme_admin"].pk})
    assert recipients(mailoutbox) == ["acme_admin@example.com"]
    assert mailoutbox[0].subject.startswith("[DeskFlow #1] Assigned to you")

    mailoutbox.clear()
    act("acme_agent").patch("/api/tickets/2/", {"assignee_id": people["acme_agent"].pk})
    assert mailoutbox == []  # assigned to themselves


def test_changes_that_are_refused_send_nothing(act, mailoutbox):
    response = act("alice").patch("/api/tickets/1/", {"priority": "urgent"})  # requesters can't
    assert response.status_code == 403
    assert mailoutbox == []


def test_users_without_email_are_skipped(act, people, mailoutbox):
    people["alice"].email = ""
    people["alice"].save()
    act("acme_agent").post("/api/tickets/1/comments/", {"body": "Hello"})
    assert mailoutbox == []


def test_line_breaks_in_title_cannot_break_the_subject(act, mailoutbox):
    act("alice").post("/api/tickets/", {"title": "Printer\nBcc: attacker@example.com"})
    subjects = {message.subject for message in mailoutbox}
    assert all("\n" not in subject for subject in subjects)
    assert all(message.bcc == [] for message in mailoutbox)


def test_mail_server_failure_does_not_fail_the_request(act, mailoutbox, monkeypatch):
    def broken_send(self, *args, **kwargs):
        raise ConnectionRefusedError("mail server down")

    monkeypatch.setattr("django.core.mail.EmailMultiAlternatives.send", broken_send)
    response = act("acme_agent").post("/api/tickets/1/comments/", {"body": "Hi"})
    assert response.status_code == 201  # the reply is saved; the email problem is only logged
