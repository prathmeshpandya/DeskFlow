"""How users look in the API's JSON. A serializer turns model objects into JSON and back."""

from rest_framework import serializers

from accounts.models import User
from tenants.models import Tenant


class UserSummarySerializer(serializers.ModelSerializer):
    """A small view of a user, embedded in tickets and comments. No email, no tenant details."""

    class Meta:
        model = User
        fields = ["id", "username", "first_name", "last_name", "role"]
        read_only_fields = fields


class TenantSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tenant
        fields = ["name", "slug"]
        read_only_fields = fields


class MeSerializer(serializers.ModelSerializer):
    """GET /api/me/: who is logged in, which company, which role."""

    tenant = TenantSerializer(read_only=True)

    class Meta:
        model = User
        fields = ["id", "username", "email", "first_name", "last_name", "role", "tenant"]
        read_only_fields = fields
