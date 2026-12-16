#!/bin/sh
# Backups in a second place (ENT-10). Called after each backup; does nothing until the admin switches it on (Admin, Vitals, kv ops/secondCopy) AND the server has a place and a key.
#   second-copy.sh copy FILE.dump     locks the dump with the key, puts it in the second place, and takes away copies older than the admin's days (never the newest three)
#   second-copy.sh bring-back         the newest copy from the second place: checksum, unlock, restore into a throwaway database (restore-test.sh), note the result. Needs ADMIN_URL
# BACKUP_SECOND_URI   s3://another-bucket/path, in another region, or a folder like /mnt/second (another machine's disk). Never the place of the first backup
#                     Unset: the place and region the owner typed in the admin (kv ops/secondCopy)
# BACKUP_SECOND_KEY   at least 32 characters. Without it a copy can't be opened: keep it away from this server as well
# NOTE_DB             the live database; unset: the PG* variables are used, as the backup jobs do
set -eu
HERE=$(cd "$(dirname "$0")" && pwd); KEEP_AT_LEAST=3; WHAT="${1:-}"; NAME=""; umask 077
URI="${BACKUP_SECOND_URI:-}"; URI="${URI%/}"
db() { PGCONNECT_TIMEOUT=10 PGOPTIONS='-c statement_timeout=10s -c lock_timeout=5s' psql ${NOTE_DB:+"$NOTE_DB"} -qXtA "$@"; }
set_in_admin() { db -v k="$1" 2>/dev/null <<'SQL' || true
SELECT value->>:'k' FROM kv WHERE ns = 'ops' AND key = 'secondCopy';
SQL
}
if [ -z "$URI" ]; then
  URI=$(set_in_admin place); URI="${URI%/}"; BACKUP_SECOND_REGION=$(set_in_admin region)
  printf '%s' "$URI" | grep -Eq '^(s3://[a-z0-9][a-z0-9./A-Za-z_-]*|/[A-Za-z0-9/_-]+)$' || URI=""
fi
case "$URI" in s3://?*) KIND=s3;; /?*) KIND=folder;; *) KIND="";; esac
note() {   # KEY ok bytes users words: one row for the admin page, values never pasted into the SQL
  db -v k="$1" -v ok="$2" -v bytes="$3" -v users="$4" -v err="$5" -v name="$NAME" -v place="$URI" -v kind="$KIND" >/dev/null 2>&1 <<'SQL' || echo "second copy: the note for the admin page failed" >&2
INSERT INTO kv (ns, key, value) VALUES ('ops', :'k', json_build_object('at', extract(epoch from now())::bigint, 'ok', :'ok'::boolean, 'name', NULLIF(:'name', ''), 'bytes', NULLIF(:'bytes', '')::bigint,
  'users', NULLIF(:'users', '')::bigint, 'error', NULLIF(:'err', ''), 'place', :'place', 'kind', :'kind'))
ON CONFLICT (ns, key) DO UPDATE SET value = excluded.value;
SQL
}
ROW=secondState; if [ "$WHAT" = bring-back ]; then ROW=secondDrill; fi
stop() { echo "second copy: $1" >&2; note "$ROW" false "" "" "$1"; exit 1; }
sum() { if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d' ' -f1; else shasum -a 256 "$1" | awk '{print $1}'; fi; }
OURS='^vibeloop-[0-9]{8}[-T][0-9]{6}Z?\.dump\.enc$'
S3() { aws ${BACKUP_SECOND_REGION:+--region "$BACKUP_SECOND_REGION"} s3 "$@"; }
names() { if [ "$KIND" = s3 ]; then S3 ls "$URI/" | awk '{print $NF}'; else ls -1 "$URI"; fi | grep -E "$OURS" | sort; }
held() { if [ "$KIND" = s3 ]; then S3 ls "$URI/" | awk '{n += $3} END {printf "%.0f", n}'; else find "${URI:?}" -maxdepth 1 -type f -exec wc -c {} \; | awk '{n += $1} END {printf "%.0f", n}'; fi; }
put() { if [ "$KIND" = s3 ]; then S3 cp "$1" "$URI/$2" --only-show-errors; else cp "$1" "$URI/$2.part" && mv "$URI/$2.part" "$URI/$2"; fi; }
get() { if [ "$KIND" = s3 ]; then S3 cp "$URI/$1" "$2" --only-show-errors; else cp "$URI/$1" "$2"; fi; }
take_away() {   # one old copy and its checksum; only a name of ours, only inside the second place
  old="${1:?}"; printf '%s\n' "$old" | grep -Eq "$OURS" || return 1
  if [ "$KIND" = s3 ]; then S3 rm "${URI:?}/${old:?}" --only-show-errors && S3 rm "${URI:?}/${old:?}.sha256" --only-show-errors
  else rm -f "${URI:?}/${old:?}" "${URI:?}/${old:?}.sha256"; fi
}
tidy() {   # takes away copies older than the admin's days, never the newest three
  DAYS=$(db -c "SELECT value->>'days' FROM kv WHERE ns = 'ops' AND key = 'secondCopy'" 2>/dev/null || true)
  case "$DAYS" in ''|*[!0-9]*) DAYS=0;; esac
  if [ "$DAYS" -ge 7 ] && [ "$DAYS" -le 45 ]; then
    CUT=$(day_of $(( $(date +%s) - DAYS * 86400 ))); ALL=$(names); N=$(printf '%s\n' "$ALL" | wc -l | tr -d ' ')
    if [ "$N" -gt "$KEEP_AT_LEAST" ]; then
      for o in $(printf '%s\n' "$ALL" | head -n $(( N - KEEP_AT_LEAST ))); do
        d=$(printf '%s' "$o" | cut -c10-17)
        if [ "$d" -lt "$CUT" ]; then take_away "$o" || echo "second copy: $o could not be taken away" >&2; fi
      done
    fi
  fi
}
day_of() { date -u -d "@$1" +%Y%m%d 2>/dev/null || date -u -r "$1" +%Y%m%d; }

case "$WHAT" in copy|bring-back) ;; *) echo "usage: second-copy.sh copy FILE.dump | bring-back" >&2; exit 2;; esac
if [ "$WHAT" = copy ]; then
  ON=$(db -c "SELECT coalesce(value->>'on', 'false') FROM kv WHERE ns = 'ops' AND key = 'secondCopy'" 2>/dev/null) || { echo "second copy: the switch could not be read" >&2; exit 1; }
  [ "$ON" = true ] || exit 0
fi
[ -n "$KIND" ] || stop "no second place is set"
KEY="${BACKUP_SECOND_KEY:-}"; [ "${#KEY}" -ge 32 ] || stop "no key for the second place is set on the server"
if [ "$KIND" = s3 ]; then
  B="${URI#s3://}"; if [ "${B%%/*}" = "${BACKUP_BUCKET:-}" ]; then stop "the second place is the same bucket as the first"; fi
else [ -d "$URI" ] || stop "the second place can't be reached"; fi
command -v openssl >/dev/null 2>&1 || stop "openssl is missing"
export BACKUP_SECOND_KEY
TMP=$(mktemp -d); trap 'rm -rf "${TMP:?}"' EXIT; trap 'exit 1' INT TERM

if [ "$WHAT" = copy ]; then
  F="${2:-}"; [ -f "$F" ] || stop "no such backup"
  if [ "$KIND" = folder ] && [ "$(cd "$(dirname "$F")" && pwd -P)" = "$(cd "$URI" && pwd -P)" ]; then stop "the second place is the folder of the first backup"; fi
  NAME="$(basename "$F").enc"; printf '%s\n' "$NAME" | grep -Eq "$OURS" || stop "not the name of a backup"
  openssl enc -aes-256-cbc -pbkdf2 -iter 200000 -salt -pass env:BACKUP_SECOND_KEY -in "$F" -out "$TMP/x" || stop "the copy could not be locked"
  sum "$TMP/x" > "$TMP/s"
  MOST=$(set_in_admin mostGb); case "$MOST" in ''|*[!0-9]*) MOST=0;; esac
  over() { [ "$MOST" -gt 0 ] && [ $(( $(held) + $(wc -c < "$TMP/x") )) -gt $(( MOST * 1000000000 )) ]; }
  if over; then tidy; fi   # old copies may make the room
  if over; then stop "the second place would go above the admin's limit of $MOST GB"; fi
  { put "$TMP/x" "$NAME" && put "$TMP/s" "$NAME.sha256"; } || stop "the copy did not arrive"
  names | grep -qxF "$NAME" || stop "the copy is not in the second place"
  tidy
  note secondState true "$(wc -c < "$TMP/x" | tr -d ' ')" "" ""; echo "second copy ok: $NAME"
else
  [ -n "${ADMIN_URL:-}" ] || stop "set ADMIN_URL (a role that may CREATE DATABASE)"
  NAME=$(names | tail -1); [ -n "$NAME" ] || stop "nothing is in the second place yet"
  { get "$NAME" "$TMP/x" && get "$NAME.sha256" "$TMP/s"; } || stop "the copy could not be fetched"
  [ "$(sum "$TMP/x")" = "$(awk 'NR==1{print $1}' "$TMP/s")" ] || stop "the copy is damaged: its checksum is wrong"
  D="$TMP/${NAME%.enc}"; openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -pass env:BACKUP_SECOND_KEY -in "$TMP/x" -out "$D" 2>/dev/null || stop "the copy can't be opened with this key"
  sum "$D" > "$D.sha256"
  OUT=$(NOTE_DB="" KEEP=0 bash "$HERE/restore-test.sh" "$D") || stop "the copy could not be restored"
  U=$(printf '%s' "$OUT" | sed -n 's/.*users=\([0-9][0-9]*\).*/\1/p'); note secondDrill true "$(wc -c < "$TMP/x" | tr -d ' ')" "$U" ""; echo "brought back: $OUT"
fi
