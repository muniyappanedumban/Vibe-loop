#!/bin/sh
# Every compose action on the rolled-back version goes through this file: rollback.sh up -d --no-build --no-deps api   (NOT TESTED)
# It stands in <saved folder>/rollback. It refuses before anything starts if the held file isn't exactly the expected one.
set -eu
cd "$(dirname "$0")/.."
case "${1:-}" in ''|-*) echo "refused: begin with a compose command, not an option" >&2; exit 1;; esac   # against mistakes (another -f or -p), not a security boundary
f=rollback/routes_trust.hold.py
[ -f "$f" ] && [ ! -L "$f" ] || { echo "refused: $f is missing or isn't a regular file" >&2; exit 1; }
echo "759d0a7aa181c49efee53c8c3c60435fc83cc85d90cd60094ea4aa3e36badb1c  $f" | sha256sum -c - >/dev/null || { echo "refused: $f isn't the expected file" >&2; exit 1; }
files="-p vibeloop-prod -f docker-compose.yml -f docker-compose.override.yml -f rollback/docker-compose.rollback.yml"
# shellcheck disable=SC2086  (the list has no spaces inside its names)
docker compose $files config --quiet
exec docker compose $files "$@"
