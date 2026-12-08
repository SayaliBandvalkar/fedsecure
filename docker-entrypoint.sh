#!/bin/sh
# Startup steps for the FedSecure container.
set -e

echo "==> Waiting for the database..."
python - <<'PY'
import os, sys, time
import django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "fedsecure.settings")
django.setup()
from django.db import connection
for attempt in range(1, 31):
    try:
        connection.ensure_connection()
        print("    database is ready")
        break
    except Exception as exc:
        print(f"    not ready yet ({attempt}/30): {str(exc).strip().splitlines()[0]}")
        time.sleep(2)
else:
    sys.exit("Could not connect to the database. Check DATABASE_URL.")
PY

echo "==> Applying database migrations..."
python manage.py migrate --noinput

echo "==> Creating default users (if missing)..."
python manage.py create_default_users

if [ "${SEED_DEMO_DATA:-False}" = "True" ]; then
    echo "==> Adding demo data (SEED_DEMO_DATA=True)..."
    python manage.py seed_data
fi

echo "==> Starting FedSecure on port ${PORT:-8000}"
exec gunicorn fedsecure.wsgi:application \
    --bind "0.0.0.0:${PORT:-8000}" \
    --workers "${GUNICORN_WORKERS:-3}" \
    --timeout "${GUNICORN_TIMEOUT:-120}" \
    --access-logfile -
