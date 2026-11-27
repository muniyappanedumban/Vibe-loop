#!/bin/sh
# Nightly logical backup of the production RDS database to S3 (in addition to RDS automated snapshots).
# Credentials for S3 come from the EC2 instance role (no keys on disk). Each dump gets a .sha256 next to it.
set -eu
apk add --no-cache aws-cli >/dev/null 2>&1 || true
while true; do
  ts=$(date -u +%Y%m%dT%H%M%SZ); f=/tmp/vibeloop-$ts.dump
  if pg_dump -Fc -f "$f"; then
    sha256sum "$f" | sed 's#/tmp/##' > "$f.sha256"
    aws s3 cp "$f" "s3://$BACKUP_BUCKET/db/$(basename "$f")" --only-show-errors && aws s3 cp "$f.sha256" "s3://$BACKUP_BUCKET/db/$(basename "$f").sha256" --only-show-errors \
      && echo "$(date -u +%FT%TZ) backup ok $(basename "$f")" || echo "$(date -u +%FT%TZ) backup UPLOAD FAILED" >&2
  else echo "$(date -u +%FT%TZ) pg_dump FAILED" >&2; fi
  rm -f "$f" "$f.sha256"; sleep "${EVERY_SEC:-86400}"
done
