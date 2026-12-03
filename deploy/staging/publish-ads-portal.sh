#!/usr/bin/env bash
# Build the Glow Adworks advertiser portal (web/) and publish it to staging at https://<ADMIN_HOST>/ads/ (same origin
# as admin and /app/, so no CORS change is needed). Run only when the owner says deploy.
#   STAGING_SSH="ubuntu@<host>" SSH_KEY=~/.ssh/<key>.pem deploy/staging/publish-ads-portal.sh
exec bash "$(dirname "$0")/publish-web-app.sh" ads
