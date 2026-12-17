"""GET /api/health/ - used by the hosting platform to check that the service is alive.

Public on purpose (the host doesn't log in), and it reveals nothing except "ok". It also opens
a database connection, so a broken database shows up as "unhealthy" instead of a working-looking
server that fails on every real request.
"""

from django.db import connection
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response


@extend_schema(tags=["health"], responses=inline_serializer("Health", {"status": serializers.CharField()}))
@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def health(request):
    try:
        connection.ensure_connection()
    except Exception:  # noqa: BLE001 - any database problem means "not healthy"
        return Response({"status": "database unavailable"}, status=503)
    return Response({"status": "ok"})
