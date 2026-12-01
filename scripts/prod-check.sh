#!/bin/sh
# Checks a stack started with compose.prod.yaml (used by CI with
# CRM_DOMAIN=localhost; on a server run it with the real domain and without -k:
#   CRM_URL=https://crm.example.com CURL_INSECURE= sh scripts/prod-check.sh).
set -eu

cd "$(dirname "$0")/.."

CRM_URL="${CRM_URL:-https://localhost}"
insecure="${CURL_INSECURE--k}"

echo "1/5 The login page is served over HTTPS"
curl --fail --silent --show-error $insecure "${CRM_URL}/login" | grep -q 'lang="ru"'

echo "2/5 The API answers through the entrance"
curl --fail --silent --show-error $insecure "${CRM_URL}/api/v1/health" | grep -q '"status":"ok"'

echo "3/5 Plain HTTP is redirected to HTTPS, HSTS is set"
plain=$(printf '%s' "$CRM_URL" | sed 's|^https://|http://|')
code=$(curl --silent --output /dev/null --write-out '%{http_code}' "${plain}/login")
[ "$code" = "308" ] || [ "$code" = "301" ] || { echo "Expected a redirect, got ${code}" >&2; exit 1; }
curl --silent --show-error $insecure --head "${CRM_URL}/login" | grep -qi '^strict-transport-security:'

echo "4/5 The application ports are not published on the host"
for port in 3000 8000; do
  if curl --silent --max-time 3 --output /dev/null "http://127.0.0.1:${port}/"; then
    echo "Port ${port} answers on the host; it must not." >&2
    exit 1
  fi
done

echo "5/5 The backup job has written a database dump"
tries=0
until docker compose exec -T backup sh -c 'ls /backups/db/crm-*.dump >/dev/null 2>&1'; do
  tries=$((tries + 1))
  [ "$tries" -lt 30 ] || { echo "No database dump after 60 seconds." >&2; exit 1; }
  sleep 2
done
docker compose exec -T backup sh -c 'pg_restore --list "$(ls -t /backups/db/crm-*.dump | head -1)" >/dev/null'

echo "Production check passed."
