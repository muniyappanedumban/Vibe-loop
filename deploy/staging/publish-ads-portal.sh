#!/usr/bin/env bash
# Build the Glow Adworks advertiser portal (web/) and publish it to staging at https://<ADMIN_HOST>/ads/ (same origin
# as admin and /app/, so the API's CORS rule already allows it; no CORS change needed). Needs SSH to the staging host.
# Run only when the owner says deploy.
#   STAGING_SSH="ubuntu@<host>" SSH_KEY=~/.ssh/<key>.pem deploy/staging/publish-ads-portal.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; cd "$ROOT/web"
: "${STAGING_SSH:?set STAGING_SSH=user@host}"; KEY=${SSH_KEY:+-i $SSH_KEY}
[ -d node_modules ] || npm ci --no-audit --no-fund
rm -rf dist
VITE_API_URL=https://api-staging.vibeloop.dendoadd.in npm run build >/dev/null
COPYFILE_DISABLE=1 tar -C dist -czf - . | ssh $KEY "$STAGING_SSH" 'set -e; d=~/vibeloop/deploy/staging/ads-portal; mkdir -p $d.new && tar -xzf - -C $d.new && rm -rf $d.old && { [ -d $d ] && mv $d $d.old || true; } && mv $d.new $d && echo published'
echo "Advertiser portal: https://<ADMIN_HOST>/ads/"
