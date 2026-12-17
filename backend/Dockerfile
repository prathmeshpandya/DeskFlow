# DeskFlow API image (Django + gunicorn).
#   docker build -t deskflow-api backend
#   docker run --rm -p 8000:8000 -e DATABASE_URL=... -e DJANGO_SECRET_KEY=... deskflow-api
#
# Two stages: the builder installs packages exactly as uv.lock pins them; the final image gets
# only the installed result, the code and the collected static files.

# ---- Stage 1: install packages ---------------------------------------------------------------
FROM python:3.12-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:0.10.8 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=0
WORKDIR /app

# Packages first, in their own cached layer: a code-only change skips this slow step.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

COPY . .
# Copy the admin's CSS/JS into /app/staticfiles for WhiteNoise. collectstatic doesn't touch the
# database, but settings.py needs these values to load, so build-only placeholders are given.
RUN DJANGO_SECRET_KEY=build-only DJANGO_DEBUG=false DATABASE_URL=postgres://build@localhost/build \
    .venv/bin/python manage.py collectstatic --noinput


# ---- Stage 2: the image that runs --------------------------------------------------------------
FROM python:3.12-slim
RUN useradd --create-home --uid 1000 deskflow   # run as an ordinary user, not root
WORKDIR /app
COPY --from=builder --chown=deskflow /app /app

# PATH: python and gunicorn mean the ones in .venv. PYTHONUNBUFFERED: logs appear immediately.
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 PORT=8000 DJANGO_DEBUG=false
USER deskflow
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/api/health/', timeout=4)"

# start.sh: apply database migrations, optionally load the demo data, then start gunicorn.
CMD ["sh", "start.sh"]
