#!/usr/bin/env bash
# Daily backup of MySQL + media. Keeps 14 days.  cron:  30 2 * * * /opt/gamewala/scripts/backup.sh >> /var/log/gamewala-backup.log 2>&1
# Restore:
#   gunzip -c db-YYYYMMDD.sql.gz | mysql -u root -p gamewala
#   tar -xzf media-YYYYMMDD.tar.gz -C /opt/gamewala/backend/
set -euo pipefail
cd "$(dirname "$0")/.."
set -a; [ -f .env ] && . ./.env; set +a
DEST="${BACKUP_DIR:-/var/backups/gamewala}"
STAMP=$(date +%Y%m%d-%H%M)
mkdir -p "$DEST"
mysqldump --single-transaction --routines --no-tablespaces -h "${DB_HOST:-127.0.0.1}" -P "${DB_PORT:-3306}" \
  -u "${DB_USER}" -p"${DB_PASSWORD}" "${DB_NAME:-gamewala}" | gzip > "$DEST/db-$STAMP.sql.gz"
MEDIA="${MEDIA_ROOT:-backend/media}"
[ -d "$MEDIA" ] && tar -czf "$DEST/media-$STAMP.tar.gz" -C "$(dirname "$MEDIA")" "$(basename "$MEDIA")"
find "$DEST" -type f -mtime +14 -delete
echo "Backup done: $DEST ($STAMP)"
