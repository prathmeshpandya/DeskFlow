"""Email notifications: who hears about what.

    New ticket          -> the company's agents and admins; the requester gets a confirmation
    Public reply        -> staff reply: the requester. Requester reply: the assignee, or every
                           agent and admin if nobody is assigned. Internal notes send nothing.
    Assigned            -> the new assignee (unless they assigned the ticket to themselves)

Nobody is emailed about their own action (except the new-ticket confirmation), and users without
an email address are skipped.

Emails are sent with transaction.on_commit(): only after the change is really saved in the
database. If saving fails and is rolled back, no email goes out about something that didn't happen.
A mail server problem is logged and never turns a successful save into an error for the user.
"""

import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.template.loader import render_to_string

from accounts.models import User
from tickets.models import Comment, Ticket

logger = logging.getLogger(__name__)


def _staff_of(tenant) -> list[User]:
    return list(User.objects.filter(
        tenant=tenant, role__in=[User.Role.AGENT, User.Role.ADMIN], is_active=True,
    ))


def _send(recipients, *, actor, ticket: Ticket, subject: str, intro: str, message: str = "",
          include_actor: bool = False) -> None:
    """Queue one personal email per recipient, to go out once the database change is committed.
    The person who did the action is left out, except for confirmations (include_actor=True)."""
    people = {user.pk: user for user in recipients if user is not None}  # de-duplicate
    if not include_actor:
        people.pop(getattr(actor, "pk", None), None)
    people = [user for user in people.values() if user.email]

    ticket_url = f"{settings.FRONTEND_URL}/tickets/{ticket.number}"
    for recipient in people:
        context = {
            "recipient": recipient, "ticket": ticket, "intro": intro, "message": message,
            "author": actor.username if actor else "", "ticket_url": ticket_url,
        }
        email = EmailMultiAlternatives(
            # split()/join() turns any line breaks into spaces: email headers must be one line.
            subject=" ".join(f"[DeskFlow #{ticket.number}] {subject}".split()),
            body=render_to_string("tickets/email/notification.txt", context),  # plain-text version
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[recipient.email],
        )
        email.attach_alternative(render_to_string("tickets/email/notification.html", context), "text/html")
        # `email=email` freezes this loop's email inside the lambda (otherwise every lambda would
        # see the last one).
        transaction.on_commit(lambda email=email: _deliver(email))


def _deliver(email: EmailMultiAlternatives) -> None:
    try:
        email.send()
    except Exception:  # noqa: BLE001 - any mail failure is logged, never shown to the user
        logger.exception("Could not send notification email to %s", email.to)


def ticket_created(ticket: Ticket, actor: User) -> None:
    _send(
        _staff_of(ticket.tenant), actor=actor, ticket=ticket,
        subject=f"New ticket: {ticket.title}",
        intro=f"{ticket.requester.username} opened a new {ticket.get_priority_display().lower()}-priority ticket.",
        message=ticket.description,
    )
    _send(
        [ticket.requester], actor=actor, ticket=ticket,
        subject=f"We received your ticket: {ticket.title}",
        intro="Thanks, your ticket was created. The IT team will get back to you here.",
        include_actor=True,  # a confirmation goes to the person who just opened the ticket
    )


def comment_added(comment: Comment) -> None:
    if comment.is_internal:
        return  # internal notes are for staff working on the ticket; no email at all
    ticket, author = comment.ticket, comment.author
    if author.is_agent_or_admin:
        recipients = [ticket.requester]
    elif ticket.assignee is not None:
        recipients = [ticket.assignee]
    else:
        recipients = _staff_of(ticket.tenant)
    _send(
        recipients, actor=author, ticket=ticket,
        subject=f"New reply: {ticket.title}",
        intro=f"There is a new reply on ticket #{ticket.number}.",
        message=comment.body,
    )


def ticket_assigned(ticket: Ticket, actor: User) -> None:
    if ticket.assignee is None:
        return
    _send(
        [ticket.assignee], actor=actor, ticket=ticket,
        subject=f"Assigned to you: {ticket.title}",
        intro=f"{actor.username} assigned this ticket to you.",
        message=ticket.description,
    )
