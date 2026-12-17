"""Vercel build step for the API (see [tool.vercel.scripts] in pyproject.toml).

Vercel runs this after installing the packages and before deploying. Vercel itself runs
collectstatic, because settings.py has STATIC_ROOT.

Only production deployments touch the database. Preview deployments (built for every pushed
branch) share the same environment variables, and must never migrate or seed the real database.
"""

import os

import django
from django.core.management import call_command


def main() -> None:
    if os.environ.get("VERCEL_ENV") != "production":
        print("Preview build: skipping database migrations and demo data.")
        return

    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    django.setup()

    call_command("migrate", interactive=False)  # bring the tables up to date with the code
    if os.environ.get("DESKFLOW_ALLOW_DEMO_SEED", "").lower() == "true":
        call_command("seed_demo")  # safe to repeat: only adds what's missing


if __name__ == "__main__":
    main()
