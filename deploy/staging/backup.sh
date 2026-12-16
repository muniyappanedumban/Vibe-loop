#!/bin/sh
# Nightly staging DB backup (runs inside the `backup` container): pg_dump -Fc + SHA-256 file, keep $KEEP_DAYS days (14, as RUNBOOK §4).
# The .sha256 holds the bare hex digest, the format scripts/ops/restore-test.sh checks before restoring.
# Restore: docker compose ... exec -T db pg_restore -U vibeloop -d vibeloop --clean --if-exists < /path/to/file.dump
set -eu
KEEP_DAYS="${KEEP_DAYS:-14}"; DIR=/backups; mkdir -p "$DIR"
while true; do
  ok=0
  ts=$(date -u +%Y%m%d-%H%M%S); f="$DIR/vibeloop-$ts.dump"
  if PGPASSWORD="$POSTGRES_PASSWORD" pg_dump -h db -U vibeloop -d vibeloop -Fc -f "$f.part" && pg_restore -f /dev/null "$f.part"; then      # the second reads it to its end: a copy that does not open is no copy
    mv "$f.part" "$f"; sha256sum "$f" | cut -d' ' -f1 > "$f.sha256"
    ok=1; echo "$(date -u +%FT%TZ) backup ok $(du -h "$f" | cut -f1) $f sha256=$(cat "$f.sha256")"
    if [ -f /second-copy.sh ]; then NOTE_DB= PGHOST=db PGUSER=vibeloop PGDATABASE=vibeloop PGPASSWORD="$POSTGRES_PASSWORD" sh /second-copy.sh copy "$f" || echo "$(date -u +%FT%TZ) SECOND COPY FAILED (the first one is fine)" >&2; fi      # off until the admin switches it on
  else rm -f "$f.part"; echo "$(date -u +%FT%TZ) BACKUP FAILED" >&2; fi
  find "$DIR" \( -name 'vibeloop-*.dump' -o -name 'vibeloop-*.dump.sha256' \) -mtime +"$KEEP_DAYS" -delete
  if [ "${ONCE:-0}" = 1 ]; then [ "$ok" = 1 ]; exit; fi      # before a deploy: one backup, not 0 if it failed
  sleep "${EVERY_SEC:-86400}"
done
