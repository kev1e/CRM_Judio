#!/bin/sh
# Creates `.env` from `.env.example` with freshly generated secrets.
# Does nothing if `.env` already exists.
#
#   sh scripts/init-env.sh                     — for a local run
#   sh scripts/init-env.sh crm.example.com     — for a server: also sets the
#                                                domain and the production overlay
set -eu

cd "$(dirname "$0")/.."

if [ -e .env ]; then
  echo ".env already exists — left untouched." >&2
  exit 0
fi

random_alnum() {
  # $1 = length
  LC_ALL=C tr -dc 'A-Za-z0-9' < /dev/urandom | head -c "$1"
}

postgres_password=$(random_alnum 32)
django_secret_key=$(random_alnum 64)

umask 077
sed \
  -e "s/change-me-postgres-password/${postgres_password}/g" \
  -e "s/change-me-django-secret-key/${django_secret_key}/g" \
  .env.example > .env

domain="${1:-}"
if [ -n "$domain" ]; then
  case "$domain" in
    *[!A-Za-z0-9.-]* | .* | *. | -*)
      rm -f .env
      echo "The domain must look like crm.example.com (no https://, no slash)." >&2
      exit 1
      ;;
  esac
  sed -i \
    -e "s/^#CRM_DOMAIN=.*/CRM_DOMAIN=${domain}/" \
    -e "s/^#COMPOSE_FILE=.*/COMPOSE_FILE=compose.yaml:compose.prod.yaml/" \
    .env
  echo "Created .env for https://${domain} with generated secrets."
  echo "Still to do by hand: put the bot's token into TELEGRAM_BOT_TOKEN."
else
  echo "Created .env with generated local secrets."
fi
