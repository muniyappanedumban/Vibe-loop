#!/usr/bin/env bash
# Proves the newest backup actually restores: checksum → restore into a throwaway database → the rows of every table, compared with the copy → drop it.
#   ADMIN_URL=postgresql://user:pass@host:5432/postgres BACKUP_DIR=/backups ./scripts/ops/restore-test.sh [dump]
# KEEP=1: the real restore. The new database stays (vibeloop_restored_…) and its name is printed; nothing that exists is touched.
# Exit code ≠ 0 means the backup is NOT usable — open an incident.
# NOTE_DB=postgresql://… (the live database): the result is noted in kv ops/drill for the admin Backups card (#53). Unset: nothing is noted.
set -euo pipefail
DRILL_OK=0; DRILL_USERS=null; DRILL_SCHEMA=""; DRILL_TABLES=null; DRILL_ROWS=null; WORK=""; T0=$(date +%s)
note_drill() {   # one row, values passed as psql variables (never pasted into the SQL)
  [[ -n "${NOTE_DB:-}" ]] || return 0
  psql "$NOTE_DB" -qX -v at="$(date +%s)" -v ok="$1" -v dump="$(basename "${DUMP:-none}")" -v users="$DRILL_USERS" -v schema="$DRILL_SCHEMA" -v tables="$DRILL_TABLES" -v rows="$DRILL_ROWS" -v secs="$(( $(date +%s) - T0 ))" -v err="${2:-}" >/dev/null 2>&1 <<'SQL' || echo "restore drill: the note for the admin page failed" >&2
INSERT INTO kv (ns, key, value) VALUES ('ops', 'drill', json_build_object('at', :'at'::bigint, 'ok', :'ok'::boolean, 'dump', :'dump', 'users', NULLIF(:'users', 'null')::bigint, 'schema', NULLIF(:'schema', ''), 'tables', NULLIF(:'tables', 'null')::bigint, 'rows', NULLIF(:'rows', 'null')::bigint, 'seconds', :'secs'::bigint, 'error', NULLIF(:'err', '')))
ON CONFLICT (ns, key) DO UPDATE SET value = excluded.value;
SQL
}
trap 'rc=$?; [[ $DRILL_OK == 1 ]] || note_drill false "exit $rc"' EXIT
[[ -n "${ADMIN_URL:-}" ]] || { echo "set ADMIN_URL (a role that may CREATE DATABASE)" >&2; exit 5; }   # not ${…:?}: with an EXIT trap, macOS bash 3.2 then ends with 0, as if the drill had passed
BACKUP_DIR="${BACKUP_DIR:-./backups}"
DUMP="${1:-$(ls -1t "$BACKUP_DIR"/vibeloop-*.dump | head -1)}"
[[ -f "$DUMP" ]] || { echo "no dump found"; exit 2; }
sha256_of() { if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d' ' -f1; else shasum -a 256 "$1" | awk '{print $1}'; fi; }   # postgres image has sha256sum, macOS has shasum
if [[ -f "$DUMP.sha256" ]]; then [[ "$(sha256_of "$DUMP")" == "$(awk 'NR==1{print $1}' "$DUMP.sha256")" ]] || { echo "CHECKSUM MISMATCH: $DUMP"; exit 3; }
elif [[ "${ALLOW_NO_CHECKSUM:-0}" == "1" ]]; then echo "WARNING: no $DUMP.sha256, integrity NOT checked (ALLOW_NO_CHECKSUM=1)" >&2
else echo "NO CHECKSUM FILE: $DUMP.sha256 missing; refusing (set ALLOW_NO_CHECKSUM=1 to override)"; exit 5; fi
# This runs against real servers on purpose (the backup jobs), so any host is allowed. What it must never do is restore into, or drop, a
# database it didn't just create: the address has one exact shape, the new name is random, and the server itself is asked before restoring.
[[ "$ADMIN_URL" =~ ^(postgres(ql)?://([^@/?#[:space:]\\]+@)?[][A-Za-z0-9.:_-]+)/[A-Za-z0-9_-]{1,63}(\?sslmode=[a-z-]+)?$ ]] \
  || { echo "ADMIN_URL must be postgresql://user:password@host:port/database, with nothing after it but ?sslmode=…"; exit 5; }
BASE="${BASH_REMATCH[1]}"; OPT="${BASH_REMATCH[4]}"; KIND=restore_test; [[ "${KEEP:-0}" == 1 ]] && KIND=restored
DB="vibeloop_${KIND}_$(od -An -N8 -tx1 /dev/urandom | tr -d ' \n')"
[[ "$DB" =~ ^vibeloop_(restore_test|restored)_[0-9a-f]{16}$ ]] || { echo "could not make a database name"; exit 5; }
psql "$ADMIN_URL" -qc "CREATE DATABASE $DB" >/dev/null   # fails if it exists: then nothing below runs, and nothing is dropped
[[ "${KEEP:-0}" == 1 ]] && echo "restoring into $DB"
trap 'rc=$?; [[ -z "$WORK" ]] || rm -rf "$WORK"; psql "$ADMIN_URL" -qc "DROP DATABASE IF EXISTS $DB" >/dev/null; [[ $DRILL_OK == 1 ]] || note_drill false "exit $rc"' EXIT
[[ "$(psql "$BASE/$DB$OPT" -tAc "select current_database() || ':' || (select count(*) from pg_class c join pg_namespace n on n.oid = c.relnamespace where n.nspname = 'public')")" == "$DB:0" ]] \
  || { echo "the connection did not reach the new, empty database: nothing was restored"; exit 6; }
# pg_restore writes the SQL and psql runs it, stopping at the first error (as --exit-on-error did). A dump from a newer pg_dump (17+) sets
# transaction_timeout, which a 16 server doesn't know: for an older server that one line is left out and nothing else (PR #548, vibeloop1).
SV=$(psql "$BASE/$DB$OPT" -tAc "show server_version_num"); [[ "$SV" =~ ^[0-9]+$ ]] || { echo "could not read the server version"; exit 6; }
old_server() { if (( SV < 170000 )); then sed -e '/^SET transaction_timeout = /d'; else cat; fi; }
# On the way through, the rows of every table in the copy are counted, to compare them with what arrived. The text itself passes unchanged.
WORK="$(mktemp -d)"
count_rows() { LC_ALL=C awk -v out="$WORK/copy" '{ print } !t && /^COPY .* FROM stdin;$/ { t = $2; n = 0; next } t && $0 == "\\." { print t "|" n > out; t = ""; next } t { n++ }'; }
pg_restore --no-owner --no-privileges --file=- "$DUMP" | old_server | count_rows | psql "$BASE/$DB$OPT" -v ON_ERROR_STOP=1 -X -q >/dev/null
q() { psql "$BASE/$DB$OPT" -tAc "$1"; }
USERS=$(q "select count(*) from users"); VER=$(q "select version_num from alembic_version" || echo "?")
[[ "$USERS" -gt 0 ]] || { echo "RESTORE EMPTY: users=0"; exit 4; }
DRILL_USERS=$USERS; DRILL_SCHEMA=$VER
[[ -s "$WORK/copy" ]] || { echo "NOTHING TO COMPARE: no table was found in the copy"; exit 7; }
LC_ALL=C sort "$WORK/copy" > "$WORK/want"
awk -F'|' -v q="'" '{ print "select " q $1 q " || chr(124) || count(*) from only " $1 ";" }' "$WORK/want" | psql "$BASE/$DB$OPT" -v rows_of_each=1 -v ON_ERROR_STOP=1 -XqtA | LC_ALL=C sort > "$WORK/got"
diff "$WORK/want" "$WORK/got" > "$WORK/diff" || { echo "ROWS DIFFER (< the copy, > restored):"; grep '^[<>]' "$WORK/diff" | head -20; exit 8; }
DRILL_TABLES=$(awk 'END { print NR }' "$WORK/want"); DRILL_ROWS=$(awk -F'|' '{ n += $2 } END { printf "%.0f", n }' "$WORK/want"); DRILL_OK=1; note_drill true
echo "same rows in all $DRILL_TABLES tables, $DRILL_ROWS rows, $(( $(date +%s) - T0 )) s"
echo "restore ok: $(basename "$DUMP") → users=$USERS posts=$(q 'select count(*) from posts') messages=$(q 'select count(*) from chat_messages' 2>/dev/null || echo '?') schema=$VER"
if [[ "${KEEP:-0}" == 1 ]]; then trap - EXIT; rm -rf "$WORK"; echo "kept: $DB"; fi
