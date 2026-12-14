#!/usr/bin/env bash
# Build the iOS app on EAS (Expo's macOS builders) and upload it to TestFlight. Run on the owner's Mac.
# Credentials are NEVER copied into the repo or GitHub: they are read at run time from the private keys folder
# (default ~/Desktop/VibeLoop-Keys, see its README) and live only in this process's environment.
#
#   deploy/ios/build-testflight.sh            staging  -> TestFlight ("VibeLoop β", staging API)
#   deploy/ios/build-testflight.sh production production profile (only after the owner approves a release)
#
# Needs: Node 20+, network. First run: EAS asks once to create/reuse the iOS distribution certificate and provisioning
# profile on Apple using the App Store Connect API key below. mobile/eas.json submit.<profile>.ios.ascAppId must hold the
# App Store Connect app's numeric Apple ID (create the app "VibeLoop" for bundle app.vibeloop.mobile first).
set -euo pipefail
PROFILE=${1:-staging}
KEYS=${VIBELOOP_KEYS:-$HOME/Desktop/VibeLoop-Keys}
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; cd "$ROOT/mobile"
[ -r "$KEYS/expo/expo-access-token.txt" ] || { echo "missing $KEYS/expo/expo-access-token.txt"; exit 1; }
ASC_KEY=$(ls "$KEYS"/apple/AuthKey_*.p8 2>/dev/null | grep -v B27MVSCSB5 | head -1)   # the App Store Connect key, not the APNs key
[ -n "$ASC_KEY" ] || { echo "missing App Store Connect API key (.p8) in $KEYS/apple"; exit 1; }
grep -q SET_AFTER_APP_STORE_CONNECT eas.json && { echo "set submit.$PROFILE.ios.ascAppId in mobile/eas.json first"; exit 1; }
export EXPO_TOKEN="$(tr -d '[:space:]' < "$KEYS/expo/expo-access-token.txt")"
export EXPO_ASC_API_KEY_PATH="$ASC_KEY" EXPO_ASC_KEY_ID="$(basename "$ASC_KEY" .p8 | sed 's/AuthKey_//')"
export EXPO_ASC_ISSUER_ID="${EXPO_ASC_ISSUER_ID:?export EXPO_ASC_ISSUER_ID (Issuer ID from the keys README) before running}"
export EXPO_APPLE_TEAM_ID=67AL8C3XV4
[ -d node_modules ] || npm ci --no-audit --no-fund
npx --yes eas-cli@latest build --platform ios --profile "$PROFILE" --non-interactive --auto-submit
