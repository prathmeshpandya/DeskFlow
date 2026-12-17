#!/bin/sh
# What the API container runs on every start.
set -e  # stop at the first failing command, so a failed migration never starts the server

# Bring the database tables up to date with the code (does nothing if they already are).
python manage.py migrate --noinput

# Demo data, only on servers that explicitly allow it (see seed_demo.py). The command is safe to
# repeat, so running it on every start just tops up anything missing.
if [ "$DESKFLOW_ALLOW_DEMO_SEED" = "true" ]; then
  python manage.py seed_demo
fi

# gunicorn: a production web server. 2 worker processes fit Render's free 512 MB of memory.
# exec: gunicorn replaces this shell, so it receives the platform's stop signal directly.
exec gunicorn config.wsgi --bind "0.0.0.0:${PORT}" --workers 2 --timeout 60 --access-logfile -
