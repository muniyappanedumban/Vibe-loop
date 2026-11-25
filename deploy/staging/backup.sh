#!/bin/sh
# Nightly staging DB backup (runs inside the `backup` container): pg_dump -Fc, keep the newest $KEEP_DAYS days.
# Restore: docker compose ... exec -T db pg_restore -U vibeloop -d vibeloop --clean --if-exists < /path/to/file.dump
set -eu
KEEP_DAYS="${KEEP_DAYS:-7}"; DIR=/backups; mkdir -p "$DIR"
while true; do
  ts=$(date -u +%Y%m%d-%H%M%S); f="$DIR/vibeloop-$ts.dump"
  if PGPASSWORD="$POSTGRES_PASSWORD" pg_dump -h db -U vibeloop -d vibeloop -Fc -f "$f.part"; then
    mv "$f.part" "$f"; echo "$(date -u +%FT%TZ) backup ok $(du -h "$f" | cut -f1) $f"
  else rm -f "$f.part"; echo "$(date -u +%FT%TZ) BACKUP FAILED" >&2; fi
  find "$DIR" -name 'vibeloop-*.dump' -mtime +"$KEEP_DAYS" -delete
  sleep "${EVERY_SEC:-86400}"
done
