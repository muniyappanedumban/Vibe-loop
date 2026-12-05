#!/bin/sh
# Staging preflight (bg vibeloop2, 5 Dec): run on the server from the repository folder, BEFORE the build and the database upgrade.
# It stops the deploy unless deploy/staging/.env holds every key the new code needs, each long enough and each different.
# It never prints a value: only the names that are missing, too short or the same as another.
# The .env file is read as text (never sourced), so nothing in it runs.
set -eu

ENV_FILE="${1:-deploy/staging/.env}"
COMPOSE="${2:-deploy/staging/docker-compose.yml}"
MIN=32
KEYS="PII_INDEX_KEY MEDIA_LINK_KEY HMAC_ROOT_KEY JWT_SECRET OTP_SECRET APPROVAL_SECRET"

[ -r "$ENV_FILE" ] || { echo "preflight: $ENV_FILE is missing or unreadable"; exit 1; }

# The value of KEY in the env file: the last KEY=... line, without "export ", surrounding quotes or a trailing CR.
value_of() {
  raw="$(sed -n "s/^[[:space:]]*\(export[[:space:]]\{1,\}\)\{0,1\}$1=//p" "$ENV_FILE" | tail -n 1 | tr -d '\r')"
  case "$raw" in
    \"*\"*) printf '%s' "$raw" | sed -e 's/^"\([^"]*\)".*$/\1/' ;;          # "quoted": what is inside the quotes
    \'*\'*) printf '%s' "$raw" | sed -e "s/^'\([^']*\)'.*\$/\1/" ;;
    *) printf '%s' "$raw" | sed -e 's/[[:space:]]\{1,\}#.*$//' -e 's/[[:space:]]*$//' ;;   # unquoted: no inline " # comment", no trailing blanks
  esac
}

fail=0
for k in $KEYS; do
  v="$(value_of "$k")"
  if [ -z "$v" ]; then echo "preflight: $k is not set (write it as $k=value, with no spaces around =)"; fail=1
  elif [ "${#v}" -lt "$MIN" ]; then echo "preflight: $k is shorter than $MIN characters"; fail=1
  fi
done

# Every pair different (compared as hashes in memory; nothing is written or printed).
seen=""
for k in $KEYS; do
  v="$(value_of "$k")"; [ -n "$v" ] || continue
  h="$(printf '%s' "$v" | sha256sum | cut -c1-64)"
  for pair in $seen; do
    if [ "${pair#*=}" = "$h" ]; then echo "preflight: $k is the same as ${pair%%=*}"; fail=1; fi
  done
  seen="$seen $k=$h"
done

# Redis: the api must be given a Redis address (the .env, or the compose file's own REDIS_URL for the bundled service).
if [ -z "$(value_of REDIS_URL)" ] && ! grep -q '^[[:space:]]*REDIS_URL:[[:space:]]*[^[:space:]]' "$COMPOSE"; then
  echo "preflight: no REDIS_URL in $ENV_FILE or $COMPOSE"; fail=1
fi

if [ "$fail" -ne 0 ]; then echo "preflight: FAILED, nothing was built or upgraded"; exit 1; fi
echo "preflight: OK ($(echo "$KEYS" | wc -w | tr -d ' ') keys set, all different; Redis address present)"
