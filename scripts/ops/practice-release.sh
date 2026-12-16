#!/usr/bin/env bash
# A practice of the night of a release on this computer, with made-up people: copy, restore, compare, upgrade, start, and both ways back. Each step is timed.
#   ADMIN_URL=postgresql://postgres:x@127.0.0.1:5555/postgres PY=/path/to/python ./scripts/ops/practice-release.sh OLD_VERSION
# OLD_VERSION is what runs now (a commit or tag). The new one is this checkout's last commit. No Docker and no download (deploy/production/rehearse.sh is the one with both).
# Only a database server on this computer is accepted; only databases it made itself are dropped. Every key is made up and kept in memory. The servers get no
# other setting of this computer, and no way out: web addresses go to a closed door.
# Not tried here: the real server's size and speed, RDS, S3, photos and videos, Caddy, the app.
set -euo pipefail
OLD="${1:?usage: practice-release.sh OLD_VERSION}"; PY="${PY:-python3}"; PORT="${PORT:-18797}"
[[ "${ADMIN_URL:-}" =~ ^(postgresql://([^@/?#[:space:]]+@)?(127\.0\.0\.1|localhost):[0-9]+)/[A-Za-z0-9_]+$ ]] || { echo "ADMIN_URL must be postgresql://user:password@127.0.0.1:port/database: this is for this computer only" >&2; exit 5; }
BASE="${BASH_REMATCH[1]}"; ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; H="$(mktemp -d)"; MADE=""; SRV=""; LOG="$H/log"
if curl -s -o /dev/null --max-time 2 "http://127.0.0.1:$PORT/"; then echo "port $PORT is in use" >&2; rm -rf "$H"; exit 5; fi
quit() { c=$?; stop; for d in $MADE; do psql "$ADMIN_URL" -qXc "DROP DATABASE IF EXISTS $d WITH (FORCE)" >/dev/null 2>&1 || true; done; [[ $c == 0 ]] || { tail -25 "$LOG" >&2 2>/dev/null || true; echo "PRACTICE FAILED" >&2; }; rm -rf "$H"; exit $c; }
stop() { if [[ -n "$SRV" ]]; then kill $(pgrep -P "$SRV") "$SRV" 2>/dev/null || true; wait "$SRV" 2>/dev/null || true; SRV=""; fi; }
trap quit EXIT
key() { "$PY" -c "import secrets; print(secrets.token_hex(24))"; }
KEYS=(); for k in JWT_SECRET APPROVAL_SECRET OTP_SECRET AI_HASH_KEY PII_INDEX_KEY MEDIA_LINK_KEY HMAC_ROOT_KEY METRICS_TOKEN SEED_PASSWORD; do KEYS+=("$k=Aa1$(key)"); done
KEYS+=("MASTER_KEY=$("$PY" -c "import base64, os; print(base64.urlsafe_b64encode(os.urandom(32)).decode())")")
run() { ( cd "$H/$1/backend"; db=$2; shift 2; exec env -i PATH="$(dirname "$PY"):/usr/bin:/bin" HOME="$H" ENV=dev PYTHONDONTWRITEBYTECODE=1 DATABASE_URL="${BASE/postgresql:/postgresql+psycopg:}/$db" MEDIA_DIR="$H/media" \
  http_proxy=http://127.0.0.1:9 https_proxy=http://127.0.0.1:9 HTTP_PROXY=http://127.0.0.1:9 HTTPS_PROXY=http://127.0.0.1:9 no_proxy=127.0.0.1,localhost "${KEYS[@]}" "$PY" "$@" ) >> "$LOG" 2>&1; }
T=$(date +%s); step() { n=$(date +%s); printf '%-62s %5s s\n' "$1" "$((n - T))"; T=$(date +%s); }
sql() { psql "$BASE/$1" -XqtAc "$2"; }
count() { sql "$1" "SELECT (SELECT count(*) FROM users) || ' people, ' || (SELECT count(*) FROM posts) || ' posts, ' || (SELECT count(*) FROM chat_messages) || ' messages ' || md5((SELECT string_agg(id || coalesce(text, ''), ',' ORDER BY id) FROM posts) || coalesce((SELECT string_agg(id || coalesce(text, ''), ',' ORDER BY id) FROM chat_messages), ''))"; }
same() { [[ "$(count "$1")" == "$2" ]] || { echo "the data changed: $2 -> $(count "$1")" >&2; exit 1; }; }
start() {   # VERSION DATABASE: it answers, with its database
  run "$1" "$2" -m uvicorn app.main:app --host 127.0.0.1 --port "$PORT" --log-level warning & SRV=$!
  for _ in $(seq 120); do kill -0 "$SRV" 2>/dev/null || { echo "the $1 server stopped" >&2; exit 1; }; curl -sf --max-time 3 "http://127.0.0.1:$PORT/health/ready" > "$H/ready" && grep -q '"db":"up"' "$H/ready" && return; sleep 0.5; done; echo "the $1 server does not answer" >&2; exit 1; }
people() {   # VERSION DATABASE NAME: somebody joins, posts and writes with that version
  run "$1" "$2" -c 'import sys
from app import models as M
from app.db import SessionLocal
n = sys.argv[1]
with SessionLocal() as db:
    us = [M.User(id=f"{n}u{i}", email=f"{n}{i}@example.in", handle=f"@{n}{i}", name=f"Person {i}", password_hash="!") for i in range(10)]
    db.add_all(us); db.flush(); db.add(M.Conv(id=f"{n}c")); db.flush()
    for u in us: db.add(M.Post(id=f"{n}p{u.id}", author_id=u.id, kind="text", text="Hello", tags=["#salem"])); db.add(M.ChatMsg(id=f"{n}m{u.id}", conv_id=f"{n}c", sender=u.id, text="Hi"))
    db.commit()' "$3"; }
head_of() { sql "$1" "SELECT string_agg(version_num, ',') FROM alembic_version"; }
restored() { sed -n 's/^kept: \(vibeloop_restored_[0-9a-f]\{16\}\)$/\1/p' "$1"; }
bring() { KEEP=1 ADMIN_URL="$ADMIN_URL" BACKUP_DIR="$H/backups" "$ROOT/scripts/ops/restore-test.sh" > "$H/restore" 2>> "$LOG" || { cat "$H/restore" >&2; exit 1; }; DB2="$(restored "$H/restore")"; [[ -n "$DB2" ]] || exit 1; MADE="$MADE $DB2"; }

for v in "old:$OLD" "new:HEAD"; do mkdir -p "$H/${v%%:*}"; git -C "$ROOT" archive "${v#*:}" backend | tar -xf - -C "$H/${v%%:*}"; done
NEW="$(git -C "$ROOT" rev-parse --short HEAD)"; echo "from $(git -C "$ROOT" rev-parse --short "$OLD") to $NEW, $(date '+%d %b %Y %H:%M')"
A="vibeloop_test_practice_$(key | cut -c1-12)"; psql "$ADMIN_URL" -qXc "CREATE DATABASE $A" > /dev/null; MADE="$A"; T=$(date +%s)
run old "$A" -m alembic upgrade head; run old "$A" -m app.seed; people old "$A" a; was="$(count "$A")"; h1="$(head_of "$A")"; step "0. The old version with made-up people (${was% *})"
DATABASE_URL="$BASE/$A" BACKUP_DIR="$H/backups" "$ROOT/scripts/ops/backup-db.sh" >> "$LOG" 2>&1; D="$(ls "$H"/backups/*.dump)"; step "1. Copy made, opened and read to its end ($(du -h "$D" | cut -f1 | tr -d ' '))"
bring; B="$DB2"; same "$B" "$was"; [[ "$(head_of "$B")" == "$h1" ]] || { echo "another migration head" >&2; exit 1; }; step "2+3. Checksum, restored into an empty database, compared"; sed -n 's/^same rows/       same rows/p' "$H/restore"; echo "       migration head $h1 in both"
run new "$B" -m alembic upgrade head; h2="$(head_of "$B")"; same "$B" "$was"; step "4a. All new migrations on the restored copy ($h1 to $h2)"
run new "$B" -m app.after_restore --check; step "4b. After a restore: the check (app.after_restore --check)"
start new "$B"; same "$B" "$was"; step "4c. The new server starts on it and answers"; stop; people new "$B" b; was2="$(count "$B")"; T=$(date +%s)
start old "$B"; same "$B" "$was2"; step "5a. Way back, code only: the old server on the upgraded database"; stop; people old "$B" c; was3="$(count "$B")"; step "     and people can join, post and write with it"
start new "$B"; same "$B" "$was3"; step "     forward again"; stop
bring; C="$DB2"; start old "$C"; same "$C" "$was"; step "5b. Way back, from the copy: restored again, the old server answers"; stop
echo "PRACTICE PASSED. What was written after the copy is lost with 5b, and kept with 5a."
