from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from rest_framework.generics import RetrieveAPIView

from accounts.models import User
from accounts.permissions import IsAgentOrAdmin, IsTenantMember
from accounts.serializers import MeSerializer, UserSummarySerializer


class MeView(RetrieveAPIView):
    """GET /api/me/ - the logged-in user, their company and role."""

    serializer_class = MeSerializer
    permission_classes = [IsTenantMember]

    def get_object(self):
        return self.request.user


@extend_schema(tags=["users"])
class UserViewSet(viewsets.ReadOnlyModelViewSet):
    """GET /api/users/ - colleagues in your company (agents/admins only), e.g. to pick an assignee."""

    serializer_class = UserSummarySerializer
    permission_classes = [IsAgentOrAdmin]

    def get_queryset(self):
        return User.objects.visible_to(self.request.user).order_by("username")
