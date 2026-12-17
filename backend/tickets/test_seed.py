"""The demo seed command must be safe to have on a real server."""

import pytest
from django.core.management import CommandError, call_command

from accounts.models import User

pytestmark = pytest.mark.django_db


@pytest.fixture
def production(settings, monkeypatch):
    """Pretend to be a real server: DEBUG off, no demo variables set."""
    settings.DEBUG = False
    monkeypatch.delenv("DESKFLOW_ALLOW_DEMO_SEED", raising=False)
    monkeypatch.delenv("DESKFLOW_DEMO_PASSWORD", raising=False)
    return monkeypatch


def test_refused_on_a_server_unless_explicitly_allowed(production):
    with pytest.raises(CommandError, match="DESKFLOW_ALLOW_DEMO_SEED"):
        call_command("seed_demo")
    assert User.objects.count() == 0


@pytest.mark.parametrize("password", ["", "short", "deskflow-demo"])
def test_server_needs_its_own_strong_demo_password(production, password):
    production.setenv("DESKFLOW_ALLOW_DEMO_SEED", "true")
    production.setenv("DESKFLOW_DEMO_PASSWORD", password)
    with pytest.raises(CommandError, match="DESKFLOW_DEMO_PASSWORD"):
        call_command("seed_demo")


def test_allowed_server_seed_creates_no_superuser(production):
    production.setenv("DESKFLOW_ALLOW_DEMO_SEED", "true")
    production.setenv("DESKFLOW_DEMO_PASSWORD", "a-long-demo-password")
    call_command("seed_demo")

    assert User.objects.filter(tenant__slug="acme").exists()
    assert not User.objects.filter(is_superuser=True).exists()
    assert not User.objects.filter(is_staff=True).exists()  # nobody can open the Django admin
    assert User.objects.get(username="acme-alice").check_password("a-long-demo-password")


def test_local_seed_creates_the_admin_and_can_run_twice(settings):
    settings.DEBUG = True
    call_command("seed_demo")
    call_command("seed_demo")  # safe to repeat: nothing is duplicated
    assert User.objects.filter(username="platform-admin", is_superuser=True).count() == 1
    assert User.objects.filter(username="acme-alice").count() == 1
