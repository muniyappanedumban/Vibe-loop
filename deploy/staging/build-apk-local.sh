#!/usr/bin/env bash
# Build the STAGING Android APK on a Mac, without GitHub Actions. This runs the same steps as the
# "Staging APK" job in .github/workflows/deploy-staging.yml.
#
#   deploy/staging/build-apk-local.sh              signed with the staging keystore (~/vibeloop-staging.jks).
#                                                  The script asks for the password in your own terminal.
#   deploy/staging/build-apk-local.sh --test-key   signed with the Android debug key, for emulator/device testing
#                                                  only. It cannot update an installed CI build (different signature).
#
# Needs Node 20+, JDK 17 and the Android SDK (ANDROID_HOME, default ~/Library/Android/sdk). The password is never
# printed, stored or passed on the command line. Output: dist-apk/VibeLoop-Staging-<versionCode>[-testkey].apk
# plus a .sha256 file.
#
# Env overrides: KEYSTORE (path), KEY_ALIAS (default vibeloop-staging), ANDROID_VERSION_CODE (default: the
# latest "Deploy staging" run number + 1, so the next CI build still installs over it), ABIS (default arm64-v8a;
# use "arm64-v8a,x86_64" for an Intel/AMD emulator).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
MODE=signed; [[ "${1:-}" == "--test-key" ]] && MODE=test
KEYSTORE="${KEYSTORE:-$HOME/vibeloop-staging.jks}"
KEY_ALIAS="${KEY_ALIAS:-vibeloop-staging}"
ABIS="${ABIS:-arm64-v8a}"
export ANDROID_HOME="${ANDROID_HOME:-$HOME/Library/Android/sdk}"
if [[ -z "${JAVA_HOME:-}" ]] && [[ -x /usr/libexec/java_home ]]; then
  JAVA_HOME="$(/usr/libexec/java_home -v 17 2>/dev/null || true)"; export JAVA_HOME
fi

if [[ -z "${ANDROID_VERSION_CODE:-}" ]]; then
  last="$(gh api 'repos/{owner}/{repo}/actions/workflows/deploy-staging.yml/runs?per_page=1' -q '.workflow_runs[0].run_number' 2>/dev/null || echo 0)"
  ANDROID_VERSION_CODE=$(( ${last:-0} + 1 ))
fi
export APP_VARIANT=staging EXPO_PUBLIC_API_URL=https://api-staging.vibeloop.dendoadd.in ANDROID_VERSION_CODE

if [[ $MODE == signed ]]; then
  [[ -f "$KEYSTORE" ]] || { echo "Keystore not found: $KEYSTORE (set KEYSTORE=... or use --test-key)"; exit 1; }
  read -r -s -p "Password for $(basename "$KEYSTORE"): " PW; echo
  [[ -n "$PW" ]] || { echo "No password entered"; exit 1; }
  PW="$PW" keytool -list -keystore "$KEYSTORE" -alias "$KEY_ALIAS" -storepass:env PW >/dev/null 2>&1 \
    || { echo "Wrong password or alias '$KEY_ALIAS' not in $KEYSTORE"; exit 1; }
  export ANDROID_KEYSTORE_PATH="$KEYSTORE" ANDROID_KEY_ALIAS="$KEY_ALIAS" ANDROID_KEYSTORE_PASSWORD="$PW" ANDROID_KEY_PASSWORD="$PW"
else
  unset ANDROID_KEYSTORE_PATH ANDROID_KEYSTORE_PASSWORD ANDROID_KEY_PASSWORD ANDROID_KEY_ALIAS || true   # debug key
fi

cd "$ROOT/mobile"
echo "== npm ci"; npm ci --no-audit --no-fund >/dev/null
echo "== expo prebuild (staging variant, versionCode $ANDROID_VERSION_CODE)"
npx expo prebuild --platform android --clean --no-install >/dev/null
echo "== gradle assembleRelease ($ABIS)"
(cd android && ./gradlew assembleRelease --no-daemon --build-cache -PreactNativeArchitectures="$ABIS" -q)

OUT="$ROOT/dist-apk"; mkdir -p "$OUT"
NAME="VibeLoop-Staging-$ANDROID_VERSION_CODE$([[ $MODE == test ]] && echo -testkey).apk"
cp android/app/build/outputs/apk/release/app-release.apk "$OUT/$NAME"
(cd "$OUT" && shasum -a 256 "$NAME" | tee "$NAME.sha256")
BT="$(ls -d "$ANDROID_HOME"/build-tools/* | sort -V | tail -1)"
"$BT/apksigner" verify --print-certs "$OUT/$NAME" | grep -E "SHA-256 digest|DN:" | head -2 || true
echo "APK: $OUT/$NAME"
