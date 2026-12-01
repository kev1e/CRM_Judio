#!/bin/sh
# Hourly backups on the server itself (compose.prod.yaml, service `backup`):
#   * a compressed dump of the database, kept for BACKUP_KEEP_DAYS days;
#   * a copy of the attachments (new and changed files are added; a file
#     removed in the CRM stays in the copy).
# This protects against a broken update or a mistake. It does NOT protect
# against losing the server: copy /backups to another place as well
# (docs/DEPLOYMENT.md).
set -eu

keep_days="${BACKUP_KEEP_DAYS:-30}"
interval="${BACKUP_INTERVAL_SECONDS:-3600}"
mkdir -p /backups/db /backups/files

while true; do
	stamp=$(date -u +%Y-%m-%dT%H-%M-%SZ)
	target="/backups/db/crm-${stamp}.dump"
	if pg_dump --format=custom --file="${target}.part" "$DATABASE_URL"; then
		mv "${target}.part" "$target"
		echo "backup: wrote ${target} ($(du -h "$target" | cut -f1))"
	else
		rm -f "${target}.part"
		echo "backup: DATABASE DUMP FAILED at ${stamp}" >&2
	fi
	if [ -d /files ]; then
		cp -au /files/. /backups/files/ || echo "backup: COPY OF FILES FAILED at ${stamp}" >&2
	fi
	find /backups/db -name 'crm-*.dump' -mtime "+${keep_days}" -delete
	find /backups/db -name '*.part' -mmin +120 -delete
	sleep "$interval"
done
