#!/usr/bin/env bash
# Build the user app for the web and publish it to staging at https://<ADMIN_HOST>/app/ (same origin as admin, so
# the API's CORS rule already allows it). Needs SSH access to the staging host. publish-ads-portal.sh does the same for the Ads Manager.
#   STAGING_SSH="ubuntu@<host>" SSH_KEY=~/.ssh/<key>.pem deploy/staging/publish-web-app.sh
# The files go INTO the folder Caddy has mounted: a new folder in its place would only be seen after a restart.
# Going back, on the host: bash deploy/production/publish-web.sh back deploy/staging/web-app --yes
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"; what="${1:-app}"
case "$what" in app) dir=web-app; at=app; src=mobile;; ads) dir=ads-portal; at=ads; src=web;; *) echo "app or ads" >&2; exit 2;; esac
: "${STAGING_SSH:?set STAGING_SSH=user@host}"
out="$(mktemp -d)"; trap 'rm -rf "$out"' EXIT
[ -d "$here/../../$src/node_modules" ] || (cd "$here/../../$src" && npm ci --no-audit --no-fund)
API_URL="${API_URL:-https://api-staging.vibeloop.dendoadd.in}" bash "$here/../production/publish-web.sh" build "$what" "$out" --yes
cp "$here/../production/publish-web.sh" "$out/"
COPYFILE_DISABLE=1 tar -C "$out" -czf - . | ssh ${SSH_KEY:+-i "$SSH_KEY"} "$STAGING_SSH" "set -e; t=\$(mktemp -d); trap 'rm -rf \"\$t\"' EXIT; tar -xzf - -C \"\$t\"; bash \"\$t/publish-web.sh\" install \"\$t\"/vibeloop-$what-*.tgz ~/vibeloop/deploy/staging/$dir --yes"
echo "https://<ADMIN_HOST>/$at/"
