"""How tickets, comments and SLA policies look in the API, and the checks on what users send.

Checks happen in two places:
  - validate...() methods: is the data itself valid? (wrong values -> 400 Bad Request)
  - create()/update(): is THIS user allowed to set these fields? (-> 403 Forbidden)
"""

from django.db import transaction
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied

from accounts import permissions as perms
from accounts.models import User
from tickets import notifications
from accounts.serializers import UserSummarySerializer
from tickets.models import Comment, SLAPolicy, SLAState, Ticket

REQUESTER_CREATE_FIELDS = {"title", "description", "priority"}
STAFF_CREATE_FIELDS = REQUESTER_CREATE_FIELDS | {"status", "assignee"}


class TicketSerializer(serializers.ModelSerializer):
    # Reading: people are shown as small objects ({"id", "username", ...}).
    requester = UserSummarySerializer(read_only=True)
    assignee = UserSummarySerializer(read_only=True)
    # Writing: the assignee is chosen by user id, e.g. {"assignee_id": 7}, or null to unassign.
    # The list of valid ids is set per request in __init__, so only colleagues can be picked.
    assignee_id = serializers.PrimaryKeyRelatedField(
        source="assignee", queryset=User.objects.none(), write_only=True, required=False, allow_null=True,
    )
    # Read-only values calculated by the model's properties.
    first_response_sla = serializers.ChoiceField(choices=SLAState.choices, read_only=True)
    resolution_sla = serializers.ChoiceField(choices=SLAState.choices, read_only=True)

    class Meta:
        model = Ticket
        fields = [
            "number", "title", "description", "status", "priority",
            "requester", "assignee", "assignee_id",
            "created_at", "updated_at",
            "first_response_due", "first_responded_at", "first_response_sla",
            "resolution_due", "resolved_at", "resolution_sla",
        ]
        read_only_fields = [
            "number", "created_at", "updated_at",
            "first_response_due", "first_responded_at", "resolution_due", "resolved_at",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request is not None:
            # Same company only: an id from another company simply "does not exist" (400).
            self.fields["assignee_id"].queryset = User.objects.visible_to(request.user)

    def validate_assignee_id(self, assignee):
        if assignee is not None and not assignee.is_agent_or_admin:
            raise serializers.ValidationError("Only agents and admins can be assigned.")
        return assignee

    def create(self, validated_data):
        user = self.context["request"].user
        allowed = STAFF_CREATE_FIELDS if user.is_agent_or_admin else REQUESTER_CREATE_FIELDS
        forbidden = set(validated_data) - allowed
        if forbidden:
            raise PermissionDenied(f"You can't set: {', '.join(sorted(forbidden))}.")
        # The company and the requester always come from the login, never from the request
        # body, so nobody can create a ticket inside another company.
        ticket = Ticket(tenant=user.tenant, requester=user, **validated_data)
        # Staff may log an already-fixed issue as "resolved": that stamps resolved_at too.
        ticket.record_status_change(previous_status=Ticket.Status.OPEN)
        ticket.save()  # assigns the number and SLA deadlines (see Ticket.save)
        notifications.ticket_created(ticket, actor=user)
        if ticket.assignee is not None:
            notifications.ticket_assigned(ticket, actor=user)
        return ticket

    @transaction.atomic
    def update(self, ticket, validated_data):
        user = self.context["request"].user
        # Only fields whose value really changes count. Sending the current value is harmless.
        changed = {field for field, value in validated_data.items() if getattr(ticket, field) != value}
        if not perms.can_edit_ticket(user, ticket, changed):
            forbidden = changed - perms.editable_ticket_fields(user, ticket)
            raise PermissionDenied(f"You can't change: {', '.join(sorted(forbidden))}.")

        previous_status = ticket.status
        for field, value in validated_data.items():
            setattr(ticket, field, value)
        if "status" in changed:
            ticket.record_status_change(previous_status)
        ticket.save()
        if "assignee" in changed:
            notifications.ticket_assigned(ticket, actor=user)
        return ticket


class CommentSerializer(serializers.ModelSerializer):
    author = UserSummarySerializer(read_only=True)

    class Meta:
        model = Comment
        fields = ["id", "author", "body", "is_internal", "created_at"]
        read_only_fields = ["id", "author", "created_at"]


class SLAPolicySerializer(serializers.ModelSerializer):
    class Meta:
        model = SLAPolicy
        fields = ["priority", "first_response_minutes", "resolution_minutes"]

    def validate(self, data):
        respond = data.get("first_response_minutes", getattr(self.instance, "first_response_minutes", None))
        resolve = data.get("resolution_minutes", getattr(self.instance, "resolution_minutes", None))
        if respond is not None and resolve is not None and resolve < respond:
            raise serializers.ValidationError("Resolution time can't be shorter than first-response time.")

        # The database allows one policy per (company, priority). The tenant isn't part of the
        # request body, so check here and return a clear 400 instead of a database error.
        tenant = self.context["request"].user.tenant
        priority = data.get("priority", getattr(self.instance, "priority", None))
        clash = SLAPolicy.objects.for_tenant(tenant).filter(priority=priority)
        if self.instance is not None:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise serializers.ValidationError({"priority": "Your company already has a policy for this priority."})
        return data
