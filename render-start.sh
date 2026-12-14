#!/bin/sh
set -eu
: "${ITAM_BOT_TOKEN:?Missing Telegram token}"
case "$DATABASE_URL" in
  postgres://*|postgresql://*) export ITAM_DATABASE_URL="postgresql+psycopg://${DATABASE_URL#*://}" ;;
  *) echo "Invalid database URL" >&2; exit 1 ;;
esac
alembic upgrade head
if [ "$ITAM_ENVIRONMENT" = demo ]; then
  python -m itam.seed
fi
exec uvicorn render_app:app --host 0.0.0.0 --port "${PORT:-10000}" --no-access-log --no-proxy-headers
