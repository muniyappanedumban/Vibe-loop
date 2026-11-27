# iOS readiness and acceptance

Status: **compatibility checked (read-only) / NOT BUILT.** No iOS build, Simulator run or device test has happened yet.
Audit: vibeloop2, 2026-11-27, against develop (Expo SDK 58, React Native 0.88.1). Sources: `mobile/package.json`, `mobile/app.json`, `mobile/app.config.js`, `backend/app/push.py`.

## Owner dependencies (blockers before any iOS build)

| Need | Why | Status |
|---|---|---|
| Apple Developer Program account (organisation) | Signing, TestFlight, App Store | **Owner: NOT DONE** |
| Bundle IDs `app.vibeloop.mobile` and `app.vibeloop.mobile.staging` registered | `app.config.js` switches between them by variant | Owner |
| Signing certificate + provisioning profiles (or EAS-managed credentials) | Build | Owner |
| **APNs key (.p8)** uploaded to Expo credentials | `backend/app/push.py` sends through the Expo push service (`exp.host`), which hands iOS pushes to APNs | Owner |
| Expo/EAS project id | `getExpoPushTokenAsync()` needs it on iOS | Owner (no `eas.json` in the repo yet) |
| A Mac with Xcode (or EAS Build) | Build | Available locally; not used yet |

## Native dependencies vs iOS

| Package | Version | iOS support | Config in repo | Verdict |
|---|---|---|---|---|
| expo-video | ~58.0.14 | Yes | plugin listed | OK. Picture-in-picture/background playback isn't configured (not needed) |
| expo-audio | ~58.0.12 | Yes | plugin with `microphonePermission` | OK. `UIBackgroundModes: audio` is only needed for background playback (not used) |
| expo-camera | ~58.0.14 | Yes | plugin with camera + mic strings | OK |
| expo-image-picker | ~58.0.10 | Yes | plugin with photos + camera strings | OK. 720p/1080p video export presets apply on iOS (#136) |
| expo-location | ~58.0.22 | Yes | `locationWhenInUsePermission` | OK |
| expo-notifications | ~58.1.9 | Yes | plugin (icon/color are Android-only) | Needs APNs key + `aps-environment` entitlement; added at prebuild |
| expo-local-authentication | ~58.0.3 | Yes | **not listed in plugins** | **Check at first prebuild**: Info.plist must contain `NSFaceIDUsageDescription`, or Face ID app lock fails. Add the plugin with `faceIDPermission` |
| expo-secure-store | ~58.0.3 | Yes | plugin listed | OK (Keychain) |
| expo-file-system, expo-document-picker, expo-clipboard, expo-speech, expo-linear-gradient, expo-status-bar | 58.x | Yes | — | OK. Document picker needs an iCloud entitlement only if `usesICloudStorage` is turned on (it isn't) |
| expo-updates | ~58.0.22 | Yes | no `updates.url` / `runtimeVersion` set | OK for store builds. OTA updates aren't configured |
| react-native-webrtc | ^155.0.1 + `@config-plugins/react-native-webrtc` ^15.0.2 | Yes (CocoaPods, bitcode off) | plugin with camera + mic strings | **Unverified on RN 0.88's New Architecture**; needs a build. No CallKit/PushKit, so incoming calls won't ring while the app is killed (see gaps) |
| @react-native-community/netinfo, async-storage, safe-area-context, screens, svg, qrcode-svg | current | Yes | — | OK |
| tweetnacl, tweetnacl-util | JS | n/a | — | OK (pure JS; E2EE claims unchanged) |
| `./plugins/withReleaseSigning` | local | Android-only (`withAppBuildGradle`) | — | OK: doesn't touch iOS |

## iOS gaps found (code/config)

| ID | Gap | Severity | Next |
|---|---|---|---|
| IOS-1 | No `eas.json` / iOS build profile | blocker | Add staging and production iOS profiles once the Apple account exists |
| IOS-2 | Face ID usage string not declared explicitly (expo-local-authentication plugin not listed) | high | Add the plugin with `faceIDPermission` |
| IOS-3 | No CallKit / VoIP push: incoming calls don't ring on a locked or killed iPhone | high for calls | CallKit + PushKit integration (a separate project); until then, label calls on iOS honestly |
| IOS-4 | react-native-webrtc on New Architecture not yet proven | medium | First Simulator build; test a 1:1 call |
| IOS-5 | iOS push needs the APNs key in Expo credentials | blocker for push | Owner uploads the key |
| IOS-6 | Web-only code paths (`document.createElement` in Settings export) are guarded by `typeof document`, so they're safe on iOS | info | — |
| IOS-7 | App Store review: account deletion in-app (exists: DPDP erase), Sign in with Apple is required only if other social logins are offered (none are; @ID + email code) | info | Keep as is |

## Acceptance matrix: NOT RUN (needs the owner's Apple account)

| Case | Simulator | iPhone (real) |
|---|---|---|
| Install + sign in (demo code on staging) | NOT RUN | NOT RUN |
| Camera, mic, photos, location permission prompts show our strings | NOT RUN | NOT RUN |
| Flick audio A2–A5 (silent switch on and off) | NOT RUN | NOT RUN |
| Push delivery (foreground / background / killed) | n/a | NOT RUN |
| Face ID app lock | NOT RUN | NOT RUN |
| 1:1 and group calls (TURN) | NOT RUN | NOT RUN |
| Hush offline outbox | NOT RUN | NOT RUN |
| Dynamic Type / VoiceOver pass | NOT RUN | NOT RUN |
