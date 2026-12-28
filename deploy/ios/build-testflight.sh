#!/usr/bin/env bash
# Build the iOS app on EAS (Expo's macOS builders) and upload it to TestFlight. Run on the owner's Mac.
# Credentials are NEVER copied into the repo or GitHub: they are read at run time from the private keys folder
# (VIBELOOP_KEYS, default ~/Desktop/VibeLoop-Keys; the owner's folder is Desktop/vibeloop/VibeLoop-Keys) and live only in this process.
#
#   deploy/ios/build-testflight.sh            staging  -> TestFlight ("VibeLoop β", staging API)
#   deploy/ios/build-testflight.sh production production profile (only after the owner approves a release)
#
# Needs: Node 20+, network. First run: EAS asks once to create/reuse the iOS distribution certificate and provisioning
# profile on Apple using the App Store Connect API key below. mobile/eas.json submit.<profile>.ios.ascAppId must hold the
# App Store Connect app's numeric Apple ID (6839949963). The Issuer ID is read from <keys>/apple/issuer-id.txt or EXPO_ASC_ISSUER_ID.
# Build and submit are two steps: EAS cannot set up the App Store Connect key by itself without a prompt, so the submit
# step gets the key through a temporary copy of eas.json that is put back afterwards (the key path never enters git).
set -euo pipefail
PROFILE=${1:-staging}
KEYS=${VIBELOOP_KEYS:-$HOME/Desktop/VibeLoop-Keys}
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; cd "$ROOT/mobile"
[ -r "$KEYS/expo/expo-access-token.txt" ] || { echo "missing $KEYS/expo/expo-access-token.txt"; exit 1; }
ASC_KEY=$(ls "$KEYS"/apple/AuthKey_*.p8 2>/dev/null | grep -v B27MVSCSB5 | sort | head -1)   # the App Store Connect team key with the Admin role (first by name), never the APNs key
[ -n "$ASC_KEY" ] || { echo "missing App Store Connect API key (.p8) in $KEYS/apple"; exit 1; }
grep -q SET_AFTER_APP_STORE_CONNECT eas.json && { echo "set submit.$PROFILE.ios.ascAppId in mobile/eas.json first"; exit 1; }
if [ -z "${EXPO_ASC_ISSUER_ID:-}" ] && [ -r "$KEYS/apple/issuer-id.txt" ]; then EXPO_ASC_ISSUER_ID="$(tr -d '[:space:]' < "$KEYS/apple/issuer-id.txt")"; fi
export EXPO_ASC_ISSUER_ID="${EXPO_ASC_ISSUER_ID:?put the Issuer ID in $KEYS/apple/issuer-id.txt (App Store Connect > Users and Access > Integrations)}"
export EXPO_TOKEN="$(tr -d '[:space:]' < "$KEYS/expo/expo-access-token.txt")"
export EXPO_ASC_API_KEY_PATH="$ASC_KEY" EXPO_ASC_KEY_ID="$(basename "$ASC_KEY" .p8 | sed 's/AuthKey_//')"
export EXPO_APPLE_TEAM_ID=67AL8C3XV4 EXPO_APPLE_TEAM_TYPE=INDIVIDUAL   # the team is an individual membership: EAS must not guess Enterprise
[ -d node_modules ] || npm ci --no-audit --no-fund
EAS="npx --yes eas-cli@latest"
echo "== build ($PROFILE)"
$EAS build --platform ios --profile "$PROFILE" --non-interactive --wait --json > /tmp/eas-build-$$.json
BUILD_ID=$(python3 -c 'import json,sys; b=json.load(open(sys.argv[1])); b=b[0] if isinstance(b,list) else b; print(b["id"])' /tmp/eas-build-$$.json)
rm -f /tmp/eas-build-$$.json
[ -n "$BUILD_ID" ] || { echo "no build id"; exit 1; }
echo "== submit build $BUILD_ID to App Store Connect"
cp eas.json /tmp/eas-json-$$.bak
trap 'cp /tmp/eas-json-$$.bak eas.json; rm -f /tmp/eas-json-$$.bak' EXIT
python3 - "$PROFILE" "$ASC_KEY" "$EXPO_ASC_KEY_ID" "$EXPO_ASC_ISSUER_ID" <<'PY'
import json, sys
profile, path, key_id, issuer = sys.argv[1:5]
e = json.load(open("eas.json"))
ios = e.setdefault("submit", {}).setdefault(profile, {}).setdefault("ios", {})
ios.update({"ascApiKeyPath": path, "ascApiKeyId": key_id, "ascApiKeyIssuerId": issuer})
json.dump(e, open("eas.json", "w"), indent=2)
PY
$EAS submit --platform ios --profile "$PROFILE" --id "$BUILD_ID" --non-interactive
echo "== sent. App Store Connect processes the build in 10 to 30 minutes; then attach it to the version and submit for review."
