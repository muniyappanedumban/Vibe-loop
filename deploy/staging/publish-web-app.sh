#!/usr/bin/env bash
# Build the user app for the web and publish it to staging at https://<ADMIN_HOST>/app/ (same origin as admin, so
# the API's CORS rule already allows it). Needs SSH access to the staging host.
#   STAGING_SSH="ubuntu@<host>" SSH_KEY=~/.ssh/<key>.pem deploy/staging/publish-web-app.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; cd "$ROOT/mobile"
: "${STAGING_SSH:?set STAGING_SSH=user@host}"; KEY=${SSH_KEY:+-i $SSH_KEY}
[ -d node_modules ] || npm ci --no-audit --no-fund
rm -rf dist-web
EXPO_BASE_URL=/app EXPO_PUBLIC_API_URL=https://api-staging.vibeloop.dendoadd.in npx expo export --platform web --output-dir dist-web >/dev/null
COPYFILE_DISABLE=1 tar -C dist-web -czf - . | ssh $KEY "$STAGING_SSH" 'set -e; d=~/vibeloop/deploy/staging/web-app; mkdir -p $d.new && tar -xzf - -C $d.new && rm -rf $d.old && { [ -d $d ] && mv $d $d.old || true; } && mv $d.new $d && echo published'
echo "User app: https://<ADMIN_HOST>/app/"
