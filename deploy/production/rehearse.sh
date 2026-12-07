#!/usr/bin/env bash
# Rehearses a production deploy, going back and going forward again on this computer, with made-up people. It never reaches a server or a provider:
# its network has no way out, its names are its own (vl8reh), every key is made up, and all of it is removed at the end.
#   deploy/production/rehearse.sh [OLD_VERSION]          checks the files and says what it would do
#   deploy/production/rehearse.sh [OLD_VERSION] --yes    does it: needs 4 GB of free memory, and building the images DOWNLOADS the packages in requirements.lock
# The commands come from .github/workflows/deploy-production.yml and from "Going back" in README.md, so those are what is tried.
# Not tried here: Caddy, the website, calls, S3 and RDS.
set -euo pipefail
YES=0; OLD=android-prod-2026120202; for x in "$@"; do if [ "$x" = --yes ]; then YES=1; else OLD="$x"; fi; done
root="$(cd "$(dirname "$0")/../.." && pwd)"; P=vl8reh; H="$(mktemp -d)"; H="$(cd "$H" && pwd -P)"
F="-f deploy/production/docker-compose.yml"; E="--env-file deploy/production/.env"; DC="docker compose $F -f rehearse.yml $E"
cd "$H"; mkdir keep bin tls
take() {   # the checkout as `git reset --hard` would leave it
  rm -rf backend deploy admin landing; git -C "$root" archive "$1" backend deploy admin landing .github | tar -xf -
  grep -rl vibeloop-prod deploy .github | while IFS= read -r f; do sed -i.bak "s/vibeloop-prod/$P/g" "$f"; rm -f "$f.bak"; done
  cp env deploy/production/.env
}
swap() { sed -e "s/vibeloop-prod/$P/g" -e "s|$F $E|$F -f rehearse.yml $E|g"; }
for k in DB_PASSWORD JWT_SECRET APPROVAL_SECRET OTP_SECRET AI_HASH_KEY PII_INDEX_KEY MEDIA_LINK_KEY HMAC_ROOT_KEY TURN_SECRET METRICS_TOKEN; do echo "$k=$(openssl rand -hex 24)"; done > env
cat >> env <<X
MASTER_KEY=$(openssl rand -base64 32 | tr '+/' '-_')
API_HOST=api.example.in
ADMIN_HOST=admin.example.in
WEB_HOST=www.example.in
DB_HOST=db
DB_USER=vibeloop
DB_NAME=vibeloop
TURN_PUBLIC_IP=192.0.2.1
S3_BUCKET=none
BACKUP_BUCKET=none
MEDIA_BACKEND=local
X
openssl req -x509 -newkey rsa:2048 -nodes -days 2 -subj /CN=db -keyout tls/key -out tls/crt 2>/dev/null
printf '#!/bin/sh\n# stands in for S3: "aws s3 cp FILE s3://bucket/db/NAME"\ncp "$3" /keep/\n' > bin/aws; chmod 755 bin/aws
cat > rehearse.yml <<X
services:
  caddy: { profiles: [never] }
  web: { profiles: [never] }
  turn: { profiles: [never] }
  api: { logging: !override { driver: json-file }, environment: { MEDIA_BACKEND: local }, depends_on: { db: { condition: service_healthy } } }
  worker: { logging: !override { driver: json-file }, environment: { MEDIA_BACKEND: local } }
  redis: { image: "redis:7.4-alpine", healthcheck: !override { test: ["CMD", "redis-cli", "ping"], interval: 2s, retries: 30 } }
  backup: { volumes: ["$H/bin/aws:/usr/local/bin/aws:ro", "$H/keep:/keep"] }
  db:
    image: postgres:16-alpine
    environment: { POSTGRES_USER: vibeloop, POSTGRES_DB: vibeloop, POSTGRES_PASSWORD: "\${DB_PASSWORD}" }
    entrypoint: ["sh", "-c", "cp /tls/* /tmp/ && chown postgres /tmp/key /tmp/crt && chmod 600 /tmp/key && exec docker-entrypoint.sh postgres -c ssl=on -c ssl_cert_file=/tmp/crt -c ssl_key_file=/tmp/key -c max_connections=200"]
    volumes: ["$H/tls:/tls:ro"]
    tmpfs: ["/var/lib/postgresql/data"]
    healthcheck: { test: ["CMD", "pg_isready", "-h", "127.0.0.1", "-U", "vibeloop"], interval: 2s, retries: 60 }
networks: { default: { internal: true } }
X
end() { c=$?; kill $(jobs -p) 2>/dev/null || true; cd "$H"; if [ $YES = 1 ]; then [ $c = 0 ] || $DC logs --tail 40 api worker db 2>&1 | tail -120 || true; $DC down -v --timeout 5 >/dev/null 2>&1 || true
  docker images --format '{{.Repository}}:{{.Tag}}' | grep "^$P-" | xargs docker rmi >/dev/null 2>&1 || true; fi; cd /; rm -rf "$H"; [ $c = 0 ] || echo "REHEARSAL FAILED" >&2; exit $c; }
trap end EXIT

# The deploy's own commands, without the ones that fetch code (take does that) or touch this computer's other images
new="$(git -C "$root" rev-parse HEAD)"
take "$new"
python3 - "$new" > raw.sh <<'X'
import re, sys
t = open(".github/workflows/deploy-production.yml").read().split("'[", 1)[1].split("]')", 1)[0]
for c in re.findall(r'^\s*"(.*)",?$', t, re.M):
    c = c.replace(r"\($s)", sys.argv[1]).replace(r"\($d)", ".").replace(r'\"', '"')
    if not re.match(r"cd |sudo |docker image prune", c): print(c)
X
swap < raw.sh > deploy.sh
sed -n '/^### Going back/,/^### \|^## /p' deploy/production/README.md | sed -n '/^```/,/^```/p' | grep -v '^```' | swap > back.sh
grep -q "alembic upgrade head" deploy.sh && grep -q "run .*backup" deploy.sh && grep -q SKIP_MIGRATE back.sh || { echo "The workflow or README has changed: read this script again" >&2; exit 1; }
n=$(grep -c "rehearse.yml" deploy.sh); [ "$n" -ge 5 ] && ! grep -q "docker compose $F $E" deploy.sh back.sh || { echo "A command would run without the rehearsal's own settings" >&2; exit 1; }
$DC config --quiet; take "$OLD"; $DC config --quiet
echo "Old: $OLD. New: $new."; echo "--- deploy"; cat deploy.sh; echo "--- going back"; cat back.sh
[ $YES = 1 ] || { echo "Nothing was started. To do it, add --yes."; exit 0; }
[ -z "$(docker ps -aq --filter "name=^$P-")" ] || { echo "A rehearsal is running already" >&2; YES=0; exit 1; }

ready() { for _ in $(seq 60); do $DC exec -T api python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/health/ready', timeout=3)" 2>/dev/null && { echo "$1: the server answers"; return; }; sleep 3; done; echo "$1: the server doesn't answer" >&2; return 1; }
count() { $DC exec -T db psql -U vibeloop -Atc "SELECT (SELECT count(*) FROM users), (SELECT count(*) FROM posts), (SELECT count(*) FROM chat_messages), (SELECT md5(string_agg(id || text, ',' ORDER BY id)) FROM chat_messages)"; }
add() {   # ten more people who write; with the version that runs now
  $DC exec -T api python - "$1" <<'X'
import sys
from app import models as M
from app.db import SessionLocal
n = sys.argv[1]
with SessionLocal() as db:
    us = [M.User(id=f"{n}u{i}", email=f"{n}{i}@example.in", handle=f"@{n}{i}", name=f"Person {i}", password_hash="!") for i in range(10)]
    db.add_all(us); db.flush(); db.add(M.Conv(id=f"{n}c")); db.flush()
    for u in us: db.add(M.Post(id=f"{n}p{u.id}", author_id=u.id, kind="text", text="Hello", tags=["#salem"])); db.add(M.ChatMsg(id=f"{n}m{u.id}", conv_id=f"{n}c", sender=u.id, text="Hi"))
    db.commit()
X
}
same() { now="$(count)"; [ "$now" = "$was" ] || { echo "$1: the data changed: $was -> $now" >&2; exit 1; }; echo "$1: the data is the same"; }
deploy() {
  ( while :; do docker exec "$P-api-1" python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/health/ready', timeout=3)" >/dev/null 2>&1 && echo up || echo down; sleep 1; done > seen ) & w=$!
  t=$(date +%s); sh deploy.sh > deploy.log 2>&1 || { kill $w; tail -60 deploy.log; exit 1; }
  ready "$1"; kill $w; echo "$1: $(($(date +%s) - t)) s; not answering in $(grep -c down seen || true) of $(wc -l < seen | tr -d ' ') looks"
}

$DC up -d --build db redis api worker > up.log 2>&1 || { tail -40 up.log; exit 1; }
ready "old version"; add a; was="$(count)"
take "$new"; deploy "deploy"; same "deploy"
ls keep/*.dump >/dev/null && [ "$(sha256sum keep/*.dump 2>/dev/null | cut -d' ' -f1 || shasum -a 256 keep/*.dump | cut -d' ' -f1)" = "$(cat keep/*.sha256)" ] && echo "backup: made, checksum right"
add b; was="$(count)"
sh back.sh > back.log 2>&1 || { tail -40 back.log; exit 1; }
ready "going back"; same "going back"; add c; was="$(count)"
deploy "forward again"; same "forward again"
$DC exec -T api python -m app.refill
[ "$($DC exec -T db psql -U vibeloop -Atc "SELECT count(*) FROM convs WHERE last_at IS NULL")" = 0 ] && [ "$($DC exec -T db psql -U vibeloop -Atc "SELECT count(*) FROM post_tags WHERE tag = 'salem'")" = 30 ] || { echo "refill left something out" >&2; exit 1; }
for i in $(seq 40); do s="$(docker inspect -f '{{.State.Health.Status}}' $P-worker-1)"; [ "$s" = healthy ] && break; sleep 5; done; [ "$s" = healthy ] || { echo "the worker is $s" >&2; exit 1; }
echo "REHEARSAL PASSED"
