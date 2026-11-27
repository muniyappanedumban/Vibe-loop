# Android acceptance

Status: **emulator only**. Real-device rows are NOT RUN; they need the owner (or a tester) with physical phones.
Last run: 2026-11-27 by vibeloop2. Screenshots are in `docs/evidence/studio-2026-11-27/` (PR #159).

## Build under test

| Item | Value | Source |
|---|---|---|
| App ID (staging) | `app.vibeloop.mobile.staging` (prod: `app.vibeloop.mobile`) | `mobile/app.config.js` |
| Build | develop `84f0eaf`, test-key signed, versionCode 139, versionName 1.0.0 | `dumpsys package` on the emulator |
| minSdk / targetSdk | **24 (Android 7.0) / 36** | `dumpsys package` (Expo SDK 58 defaults; `expo-build-properties` doesn't override them) |
| Stack | Expo SDK 58, React Native 0.88.1 | `mobile/package.json` |
| Emulator | `sdk_gphone64_arm64`, Android 15 (API 35), 1080×2400 | `getprop` |
| Backend | staging API `https://api-staging.vibeloop.dendoadd.in`, signed in as seed user `@riya.makes` (demo OTP) | |

## Emulator results

| Area | Case | Result | Evidence |
|---|---|---|---|
| Sign-in | @ID → demo code → Verify → Hub | PASS | — |
| Push | Notification permission prompt on first run | PASS (prompt shown, allowed) | — |
| Hush offline | Banner, queued message "Pending · sends when online", auto-send ✓ on reconnect | PASS | `16-offline-queued`, `17-online-sent` |
| Offline empty states | Moods / Hoods / Glow say nothing about being offline | GAP → #162 (Hush); Glow pill pending | `hush-offline-tabs`, `glow-offline` |
| Flick audio A2 | One unmuted player per clip, no overlap | PASS | `REEL_AUDIO_ROOT_CAUSE.md` |
| Flick audio A3 | Background stops all; foreground resumes only the visible clip; tab switch | PASS (comments sub-case blocked → #165) | same |
| Flick audio A4 | Mute survives a restart | BLOCKED: speaker toggle not tappable → #165 | same |
| Flick audio A5 | Silent-source clip plays, no error | PASS | same |
| Me screen | Row chevrons point right | PASS | `11-hush-me`, `12-hush-me-rows` |
| Profile | Optional labels, 36 states/UTs, remove cover, media preferences | PASS | `editprofile-optional` |
| Upload quality | 720p / 1080p HD / Original; "4K · not available yet" | PASS | `09-upload-quality` |
| Locale | PIN 636701 → Tamil Nadu | PASS | `15-pin` |
| Locale | 22-language picker | GAP on staging (old seed list overrides it) → #160 | `region-lingo-languages` |
| LifeReel | Bucket card "1 of 3 dreams done" | PASS | `26-lifereel-bucket` |
| Scroll | Hub keeps its position across a tab switch | PASS | `scroll-restore-hub` |
| Reduced motion | Respects "Remove animations" | Code-verified only (`lib/motion.tsx`, stack `animation: 'none'`) | — |

## Permissions requested by the staging APK

| Permission | Why it's there | Note |
|---|---|---|
| INTERNET, ACCESS_NETWORK_STATE, ACCESS_WIFI_STATE, WAKE_LOCK, VIBRATE | Core, NetInfo, notifications | — |
| POST_NOTIFICATIONS, RECEIVE_BOOT_COMPLETED, c2dm RECEIVE | expo-notifications / FCM | Runtime prompt on Android 13+ |
| CAMERA, RECORD_AUDIO, MODIFY_AUDIO_SETTINGS, BLUETOOTH | expo-camera, expo-audio, react-native-webrtc (calls) | BLUETOOTH is the legacy permission. Android 12+ headset routing may also need BLUETOOTH_CONNECT; check with a real headset (A6) |
| ACCESS_FINE_LOCATION, ACCESS_COARSE_LOCATION | expo-location (place tags, Nearby) | When-in-use only |
| USE_BIOMETRIC, USE_FINGERPRINT | expo-local-authentication (app lock) | USE_FINGERPRINT is deprecated but harmless |
| FOREGROUND_SERVICE, FOREGROUND_SERVICE_MEDIA_PLAYBACK | expo-video / expo-audio | Play Console asks for a foreground-service declaration |
| **SYSTEM_ALERT_WINDOW** | Pulled in by a dependency (likely react-native-webrtc or a dev artefact) | **Fixed in #167** (blocked in the manifest). Confirm it's gone from the next APK manifest (`dumpsys package` / `aapt dump permissions`) |
| Launcher badge permissions (Samsung, Huawei, HTC, Sony, Oppo, …) | ShortcutBadger via expo-notifications | Normal permissions |

## Release blockers found in config

- ~~`usesCleartextTraffic: true` allows plain HTTP~~: **fixed in #167** (cleartext off for HTTPS builds). Confirm in the next APK manifest (`android:usesCleartextTraffic` absent or false).
- The test-key build isn't the Play upload key. The owner needs the upload keystore and a Play Console listing.

## Real-device matrix: NOT RUN (needs the owner)

| Device class | Example | Status |
|---|---|---|
| Low-end Android 10–11, 2–3 GB RAM | Redmi 9A / Samsung A03 | NOT RUN |
| Mid-range Android 13–14 | Redmi Note 12 / Samsung A34 | NOT RUN |
| Flagship Android 15 | Pixel 8 / Galaxy S24 | NOT RUN |
| Audio routing A6 | Speaker, wired headset, Bluetooth | NOT RUN |
| Calls over real mobile data (TURN) | Jio / Airtel 4G | NOT RUN (TURN ports still need the AWS security group opened) |
| Push delivery when the app is killed | FCM on a real device | NOT RUN |
| Battery / data use with Flicks preload (5 muted neighbour players) | 30 min session | NOT RUN |
