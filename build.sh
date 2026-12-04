#!/usr/bin/env bash
set -o errexit

python -m pip install -r requirements.txt
python manage.py collectstatic --no-input
if [ -n "${MIGRATIONS_DATABASE_URL:-}" ]; then
    DATABASE_URL="$MIGRATIONS_DATABASE_URL" python manage.py migrate --noinput
else
    python manage.py migrate --noinput
fi
