#!/bin/sh
# One application process. Schema changes belong to a separate release job.
set -eu
python /app/scripts/preflight_paas.py --runtime
set -- uvicorn itam.main:app --host 0.0.0.0 --port "${PORT:-8000}" --no-access-log
if [ -n "${ITAM_TRUSTED_PROXY_IPS:-}" ]; then
    set -- "$@" --proxy-headers --forwarded-allow-ips "$ITAM_TRUSTED_PROXY_IPS"
else
    set -- "$@" --no-proxy-headers
fi
exec "$@"
