"""The ticket, comment and SLA policy endpoints.

Every view starts its queryset from visible_to(request.user). A ticket the user may not see
is therefore simply "not found" (404), which also hides whether it exists at all.
"""

from django.db.models import Q
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import generics, viewsets
from rest_framework.exceptions import PermissionDenied

from accounts import permissions as perms
from accounts.permissions import SLAPolicyPermission, TicketPermission
from tickets.models import Comment, SLAPolicy, Ticket
from tickets.serializers import CommentSerializer, SLAPolicySerializer, TicketSerializer

TICKET_FILTERS = [
    OpenApiParameter("status", str, enum=Ticket.Status.values, description="Only tickets with this status"),
    OpenApiParameter("priority", str, enum=[p for p, _ in Ticket._meta.get_field("priority").choices]),
    OpenApiParameter("assignee", str, description='A user id, "me" or "none"'),
    OpenApiParameter("search", str, description="Text contained in the title or description"),
]


# The URL's ticket number is an integer. Saying so here makes the generated TypeScript type
# `number` too (the router alone would describe it as a string).
TICKET_NUMBER = OpenApiParameter("number", int, OpenApiParameter.PATH, description="The ticket's number in your company")


@extend_schema(tags=["tickets"])
@extend_schema_view(
    list=extend_schema(parameters=TICKET_FILTERS),
    retrieve=extend_schema(parameters=[TICKET_NUMBER]),
    partial_update=extend_schema(parameters=[TICKET_NUMBER]),
)
class TicketViewSet(viewsets.ModelViewSet):
    """/api/tickets/ (list, create) and /api/tickets/<number>/ (read, partial update).

    No DELETE (tickets are closed, not deleted) and no PUT (send only the fields you change).
    """

    serializer_class = TicketSerializer
    permission_classes = [TicketPermission]
    lookup_field = "number"          # /api/tickets/3/ means the company's ticket #3
    lookup_value_regex = r"\d+"
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        tickets = Ticket.objects.visible_to(self.request.user).select_related("requester", "assignee")
        if self.action != "list":
            return tickets

        params = self.request.query_params
        if status := params.get("status"):
            tickets = tickets.filter(status=status)
        if priority := params.get("priority"):
            tickets = tickets.filter(priority=priority)
        if assignee := params.get("assignee"):
            if assignee == "me":
                tickets = tickets.filter(assignee=self.request.user)
            elif assignee == "none":
                tickets = tickets.filter(assignee__isnull=True)
            elif assignee.isdigit():
                tickets = tickets.filter(assignee_id=int(assignee))
        if search := params.get("search"):
            tickets = tickets.filter(Q(title__icontains=search) | Q(description__icontains=search))
        return tickets


@extend_schema(tags=["tickets"])
class TicketCommentList(generics.ListCreateAPIView):
    """/api/tickets/<number>/comments/ - read and add replies. Requesters never see internal notes."""

    serializer_class = CommentSerializer
    permission_classes = [perms.IsTenantMember]

    def get_ticket(self) -> Ticket:
        if not hasattr(self, "_ticket"):
            visible = Ticket.objects.visible_to(self.request.user)
            self._ticket = get_object_or_404(visible, number=self.kwargs["number"])
        return self._ticket

    def get_queryset(self):
        comments = Comment.objects.filter(ticket=self.get_ticket()).select_related("author")
        if not self.request.user.is_agent_or_admin:
            comments = comments.filter(is_internal=False)
        return comments

    def perform_create(self, serializer):
        ticket, user = self.get_ticket(), self.request.user
        is_internal = serializer.validated_data.get("is_internal", False)
        if not perms.can_comment(user, ticket, is_internal):
            raise PermissionDenied("Only agents and admins can write internal notes.")
        serializer.save(ticket=ticket, author=user)
        # SLA: the first PUBLIC reply from staff is the "first response" the customer was promised.
        if user.is_agent_or_admin and not is_internal:
            ticket.record_first_response()


@extend_schema(tags=["sla"])
class SLAPolicyViewSet(viewsets.ModelViewSet):
    """/api/sla-policies/ and /api/sla-policies/<priority>/ - agents read, admins change."""

    serializer_class = SLAPolicySerializer
    permission_classes = [SLAPolicyPermission]
    lookup_field = "priority"        # /api/sla-policies/urgent/
    pagination_class = None          # at most 4 rows, no need for pages

    def get_queryset(self):
        return SLAPolicy.objects.visible_to(self.request.user).order_by("priority")

    def perform_create(self, serializer):
        serializer.save(tenant=self.request.user.tenant)
