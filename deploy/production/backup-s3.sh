#!/bin/sh
# Nightly logical backup of the production RDS database to S3 (in addition to RDS automated snapshots).
# ONCE=1: one backup, then stop; not 0 if it failed (before a deploy). The .sha256 holds the bare digest, as scripts/ops/restore-test.sh reads it.
# Credentials for S3 come from the EC2 instance role (no keys on disk). Each dump gets a .sha256 next to it.
set -eu
apk add --no-cache aws-cli openssl >/dev/null 2>&1 || true
note() {   # Admin → Vitals and the alert "backup older than 26 h" read this
  PGCONNECT_TIMEOUT=10 PGOPTIONS='-c statement_timeout=10s -c lock_timeout=5s' psql -qc "INSERT INTO kv (ns, key, value) VALUES ('ops', 'backup', json_build_object('at', extract(epoch from now())::bigint, 'name', '$1', 'bytes', $2)) ON CONFLICT (ns, key) DO UPDATE SET value = excluded.value"
}
while true; do
  ok=0
  ts=$(date -u +%Y%m%dT%H%M%SZ); f=/tmp/vibeloop-$ts.dump
  if pg_dump -Fc -f "$f" && pg_restore -f /dev/null "$f"; then      # the second reads it to its end: a copy that does not open is no copy
    sha256sum "$f" | cut -d' ' -f1 > "$f.sha256"
    aws s3 cp "$f" "s3://$BACKUP_BUCKET/db/$(basename "$f")" --only-show-errors && aws s3 cp "$f.sha256" "s3://$BACKUP_BUCKET/db/$(basename "$f").sha256" --only-show-errors \
      && ok=1 && { note "$(basename "$f")" "$(wc -c < "$f" | tr -d ' ')" || echo "backup is stored, but the note for the admin page failed" >&2; } && echo "$(date -u +%FT%TZ) backup ok $(basename "$f")" || echo "$(date -u +%FT%TZ) backup UPLOAD FAILED" >&2
  else echo "$(date -u +%FT%TZ) pg_dump FAILED, or the copy does not open" >&2; fi
  if [ "$ok" = 1 ] && [ -f /second-copy.sh ]; then sh /second-copy.sh copy "$f" || echo "$(date -u +%FT%TZ) SECOND COPY FAILED (the first one is fine)" >&2; fi      # off until the admin switches it on
  rm -f "$f" "$f.sha256"
  if [ "${ONCE:-0}" = 1 ]; then [ "$ok" = 1 ]; exit; fi
  sleep "${EVERY_SEC:-86400}"
done
