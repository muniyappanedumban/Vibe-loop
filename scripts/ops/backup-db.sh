#!/usr/bin/env bash
# Nightly Postgres backup: compressed custom-format dump + SHA-256, keeps the last $KEEP_DAYS days.
#   DATABASE_URL=postgresql://user:pass@host:5432/vibeloop BACKUP_DIR=/backups ./scripts/ops/backup-db.sh
# Optional: S3_URI=s3://bucket/vibeloop (copies each dump off-site with the AWS CLI).
set -euo pipefail
: "${DATABASE_URL:?set DATABASE_URL}"
BACKUP_DIR="${BACKUP_DIR:-./backups}"; KEEP_DAYS="${KEEP_DAYS:-14}"
URL="${DATABASE_URL/postgresql+psycopg:/postgresql:}"   # SQLAlchemy URL → libpq URL
mkdir -p "$BACKUP_DIR"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"; OUT="$BACKUP_DIR/vibeloop-$STAMP.dump"
pg_dump --format=custom --compress=9 --no-owner --no-privileges --file="$OUT.part" "$URL"
[[ -s "$OUT.part" ]] && pg_restore --file=/dev/null "$OUT.part" || { rm -f "$OUT.part"; echo "BACKUP FAILED: the copy does not open" >&2; exit 1; }   # read to its end
mv "$OUT.part" "$OUT"
{ if command -v sha256sum >/dev/null 2>&1; then sha256sum "$OUT"; else shasum -a 256 "$OUT"; fi; } | awk '{print $1}' > "$OUT.sha256"   # the postgres image has no shasum
echo "backup ok: $OUT ($(du -h "$OUT" | cut -f1))"
if [[ -n "${S3_URI:-}" ]]; then aws s3 cp "$OUT" "$S3_URI/" --only-show-errors && aws s3 cp "$OUT.sha256" "$S3_URI/" --only-show-errors && echo "copied to $S3_URI"; fi
NOTE_DB="$URL" sh "$(dirname "$0")/second-copy.sh" copy "$OUT" || echo "SECOND COPY FAILED (the first one is fine)" >&2   # off until the admin switches it on
find "$BACKUP_DIR" -name 'vibeloop-*.dump*' -mtime +"$KEEP_DAYS" -delete
