#!/usr/bin/env bash
# Build the signed LoopVib bundle and put it on Google Play, with the store listing. Runs on the owner's Mac.
#
#   deploy/android/publish-play.sh                      build with the upload key, upload to the INTERNAL test track
#   deploy/android/publish-play.sh --track production   same, straight to production (after the internal test passed)
#   deploy/android/publish-play.sh --track production --rollout 0.1   production, 10 % of people first
#   deploy/android/publish-play.sh --aab dist-apk/X.aab  upload an already built, signed bundle
#   deploy/android/publish-play.sh --check               only prove the Play key works; upload nothing
#   options: --draft (release stays a draft on the track), --no-listing (texts and pictures untouched),
#            --notes-only is not needed: release notes always come from play-listing/release-notes/<lang>.txt
#
# Keys stay in the owner's private folder (VIBELOOP_KEYS, default ~/Desktop/VibeLoop-Keys):
#   android/vibeloop-upload.jks + vibeloop-upload.txt   the upload key (read by build-aab-local.sh)
#   play/service-account.json                           the Google Play API key (made once in Play Console)
# Nothing is copied into the repo or GitHub. The version code is YYYYMMDDnn (today, nn counts up) unless
# ANDROID_VERSION_CODE is set; it must be higher than every code already on Play.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
KEYS="${VIBELOOP_KEYS:-$HOME/Desktop/VibeLoop-Keys}"
SA="$KEYS/play/service-account.json"
LISTING="$ROOT/deploy/android/play-listing"
STEPS="$LISTING/OWNER_ONE_TIME_STEPS.txt"
TRACK=internal; AAB=""; EXTRA=(); CHECK=0
while [ $# -gt 0 ]; do
  case "$1" in
    --track) TRACK="$2"; shift 2 ;;
    --aab) AAB="$2"; shift 2 ;;
    --rollout) EXTRA+=(--rollout "$2"); shift 2 ;;
    --draft|--no-listing) EXTRA+=("$1"); shift ;;
    --check) CHECK=1; shift ;;
    *) echo "Unknown option: $1"; exit 1 ;;
  esac
done
case "$TRACK" in internal|alpha|beta|production) ;; *) echo "track must be internal, alpha, beta or production"; exit 1 ;; esac

if [ ! -f "$SA" ]; then
  echo "The Google Play API key is not there yet: $SA"
  echo "One-time steps for the owner are in $STEPS"
  command -v open >/dev/null && open -a TextEdit "$STEPS" || true
  exit 2
fi

# Private Python environment for the Google library (no system changes).
VENV="$ROOT/.play-venv"
if [ ! -x "$VENV/bin/python" ]; then
  echo "== making $VENV"; python3 -m venv "$VENV"
fi
"$VENV/bin/python" -c 'import googleapiclient, google.oauth2' 2>/dev/null || {
  echo "== installing the Google Play library"; "$VENV/bin/pip" install -q --upgrade pip
  "$VENV/bin/pip" install -q 'google-api-python-client>=2.100' 'google-auth>=2.23'
}
PUB="$ROOT/deploy/android/play_publish.py"

if [ "$CHECK" = 1 ]; then
  exec "$VENV/bin/python" "$PUB" --check --service-account "$SA"
fi

MAPPING=""
if [ -z "$AAB" ]; then
  if [ -z "${ANDROID_VERSION_CODE:-}" ]; then
    base="$(date +%Y%m%d)"; n=1
    while ls "$ROOT"/dist-apk/*-"${base}$(printf %02d $n)"-*.aab >/dev/null 2>&1; do n=$((n+1)); done
    ANDROID_VERSION_CODE="${base}$(printf %02d $n)"
  fi
  export ANDROID_VERSION_CODE
  echo "== building the signed bundle, version code $ANDROID_VERSION_CODE (takes a while)"
  "$ROOT/deploy/android/build-aab-local.sh"
  AAB="$(ls -t "$ROOT"/dist-apk/*-"$ANDROID_VERSION_CODE"-*.aab | head -1)"
  MAPPING="$ROOT/mobile/android/app/build/outputs/mapping/release/mapping.txt"
fi
[ -f "$AAB" ] || { echo "bundle not found: $AAB"; exit 1; }

ARGS=(--aab "$AAB" --track "$TRACK" --service-account "$SA" --listing "$LISTING" "${EXTRA[@]}")
[ -n "$MAPPING" ] && [ -f "$MAPPING" ] && ARGS+=(--mapping "$MAPPING")
"$VENV/bin/python" "$PUB" "${ARGS[@]}"
echo "DONE. Google Play now checks the release (first time: up to 7 days; later: hours). Track: $TRACK."
