"""Which URL goes to which view.

/admin/                 Django admin (platform staff)
/api/health/            "is the service up?" for the hosting platform (public)
/api/auth/token/        log in: username + password -> access and refresh tokens
/api/auth/token/refresh/  refresh token -> new access token
/api/me/                the logged-in user
/api/tickets/...        tickets and their comments
/api/users/             colleagues (agents/admins only)
/api/sla-policies/...   SLA policies
/api/schema/            the OpenAPI description of all of the above (used on Day 4)
/api/docs/              interactive API documentation (Swagger UI)
"""

from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from accounts.views import MeView, UserViewSet
from config.views import health
from tickets.views import SLAPolicyViewSet, TicketCommentList, TicketViewSet

# A router writes the URL patterns of a ViewSet for us: list/create at /tickets/,
# read/update at /tickets/<number>/.
router = DefaultRouter()
router.register("tickets", TicketViewSet, basename="ticket")
router.register("users", UserViewSet, basename="user")
router.register("sla-policies", SLAPolicyViewSet, basename="sla-policy")

api_urls = [
    path("health/", health, name="health"),
    path("auth/token/", TokenObtainPairView.as_view(), name="token_obtain"),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("me/", MeView.as_view(), name="me"),
    path("tickets/<int:number>/comments/", TicketCommentList.as_view(), name="ticket-comments"),
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path("docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
    path("", include(router.urls)),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include(api_urls)),
]
