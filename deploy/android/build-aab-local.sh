#!/usr/bin/env bash
# Build the PRODUCTION Android App Bundle (.aab) for Google Play on a Mac. Never uploads anything.
#
#   ANDROID_VERSION_CODE=1 deploy/android/build-aab-local.sh          release build (needs a clean checkout)
#   ANDROID_VERSION_CODE=1 deploy/android/build-aab-local.sh --check  same build, file name says CHECK-NOT-FOR-UPLOAD
#
# Signed with the Play upload key from the owner's private folder (VIBELOOP_KEYS, default ~/Desktop/VibeLoop-Keys):
# android/vibeloop-upload.jks + android/vibeloop-upload.txt (alias=, password=). The password only lives in this
# process's environment: it is never printed, written or passed on a command line. There is no debug-key fallback.
# ANDROID_VERSION_CODE must be higher than every version code already uploaded to Play.
# Needs Node 20+, JDK 17 and the Android SDK. Output: dist-apk/*.aab, .sha256 and .manifest.xml (merged manifest).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
MODE=release
case "${1:-}" in
  "") ;;
  --check) MODE=check ;;
  *) echo "Unknown option: $1"; exit 1 ;;
esac
[[ "${ANDROID_VERSION_CODE:-}" =~ ^[1-9][0-9]*$ ]] || { echo "Set ANDROID_VERSION_CODE to a positive whole number"; exit 1; }
if [[ $MODE == release && -n "$(git -C "$ROOT" status --porcelain)" ]]; then
  echo "The checkout has uncommitted changes: a release must be built from a commit"; exit 1
fi

KEYS="${VIBELOOP_KEYS:-$HOME/Desktop/VibeLoop-Keys}/android"
KEYSTORE="$KEYS/vibeloop-upload.jks"
INFO="$KEYS/vibeloop-upload.txt"
[[ -f "$KEYSTORE" && -f "$INFO" ]] || { echo "Upload key not found in $KEYS"; exit 1; }
KEY_ALIAS="$(sed -n 's/^alias=//p' "$INFO")"
PW="$(sed -n 's/^password=//p' "$INFO")"
[[ -n "$KEY_ALIAS" && -n "$PW" ]] || { echo "alias= or password= is missing in $INFO"; exit 1; }

export ANDROID_HOME="${ANDROID_HOME:-$HOME/Library/Android/sdk}"
if [[ -z "${JAVA_HOME:-}" ]]; then
  if [[ -d /opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home ]]; then
    JAVA_HOME=/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home
  else
    JAVA_HOME="$(/usr/libexec/java_home -v 17)"
  fi
  export JAVA_HOME
fi
KT="$JAVA_HOME/bin/keytool"
fingerprint() { sed -n 's/.*SHA256: *//p' | head -1; }
WANT="$(PW="$PW" "$KT" -list -v -keystore "$KEYSTORE" -alias "$KEY_ALIAS" -storepass:env PW 2>/dev/null | fingerprint)"
[[ -n "$WANT" ]] || { echo "The upload key can't be opened with the saved alias and password"; exit 1; }

export APP_VARIANT=production EXPO_PUBLIC_API_URL=https://api.vibeloop.dendoadd.in ANDROID_VERSION_CODE
cd "$ROOT/mobile"
echo "== npm ci"; npm ci --no-audit --no-fund >/dev/null
echo "== expo prebuild (production, versionCode $ANDROID_VERSION_CODE)"
npx expo prebuild --platform android --clean --no-install >/dev/null
grep -q "System.getenv('ANDROID_KEYSTORE_PATH') ? signingConfigs.release" android/app/build.gradle \
  || { echo "The release signing config was not applied"; exit 1; }

echo "== gradle bundleRelease"
(
  cd android
  # Only Gradle gets the password (npm and Expo scripts don't).
  ANDROID_KEYSTORE_PATH="$KEYSTORE" ANDROID_KEY_ALIAS="$KEY_ALIAS" \
  ANDROID_KEYSTORE_PASSWORD="$PW" ANDROID_KEY_PASSWORD="$PW" \
    ./gradlew bundleRelease --no-daemon --build-cache -q
)
unset PW

AAB=android/app/build/outputs/bundle/release/app-release.aab
[[ -f "$AAB" ]] || { echo "No bundle was produced"; exit 1; }
GOT="$("$KT" -printcert -jarfile "$AAB" 2>/dev/null | fingerprint)"
[[ "$GOT" == "$WANT" ]] || { echo "The bundle is NOT signed with the upload key"; exit 1; }

MANIFEST="$(find android/app/build/intermediates/merged_manifest/release android/app/build/intermediates/merged_manifests/release -name AndroidManifest.xml 2>/dev/null | head -1 || true)"
[[ -n "$MANIFEST" ]] || { echo "Merged manifest not found: the permissions can't be checked"; exit 1; }
grep -q 'package="app.vibeloop.mobile"' "$MANIFEST" || { echo "Wrong package name in the bundle"; exit 1; }
grep -q "android:versionCode=\"$ANDROID_VERSION_CODE\"" "$MANIFEST" || { echo "Wrong version code in the bundle"; exit 1; }
if grep -q 'android:debuggable="true"' "$MANIFEST"; then echo "The bundle is debuggable"; exit 1; fi
if grep -q 'android:usesCleartextTraffic="true"' "$MANIFEST"; then echo "The bundle allows plain HTTP"; exit 1; fi

OUT="$ROOT/dist-apk"; mkdir -p "$OUT"
NAME="VibeLoop-Production-$ANDROID_VERSION_CODE-$(git -C "$ROOT" rev-parse --short=8 HEAD)"
if [[ $MODE == check ]]; then NAME="$NAME-CHECK-NOT-FOR-UPLOAD"; fi
[[ ! -e "$OUT/$NAME.aab" ]] || { echo "$OUT/$NAME.aab already exists: not overwritten"; exit 1; }
cp "$AAB" "$OUT/$NAME.aab"
cp "$MANIFEST" "$OUT/$NAME.manifest.xml"
(cd "$OUT" && shasum -a 256 "$NAME.aab" | tee "$NAME.aab.sha256")
echo "Signed with the upload key: $GOT"
echo "Permissions in the merged manifest:"
grep -oE '<uses-permission[^>]*android:name="[^"]+"' "$MANIFEST" | sed -E 's/.*android:name="([^"]+)"/  \1/' | sort -u
echo "AAB: $OUT/$NAME.aab (not uploaded)"
