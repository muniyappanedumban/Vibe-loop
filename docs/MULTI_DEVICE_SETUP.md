# Multi-device setup — phone, tablet, TV, desktop (vlq #353, vibeloop4, 28 Nov 2026)

One codebase, one account, many devices. Nothing here needs a store listing or any spend.

| Device | How it runs | Status |
|---|---|---|
| Android phone | Staging APK (EAS / local Gradle) | READY: staging APK built 28 Nov |
| Android tablet | Same APK; `formFactor.ts` gives a centred column (760 px) | READY in code. Still to test on a real tablet |
| Android TV | Same APK. `plugins/withAndroidTV.js` adds the TV launcher entry, makes touch optional, and sets a banner | READY in code. Needs a new APK build plus a TV/emulator test. The portrait lock means TV shows a letterboxed column until a landscape pass |
| iPhone | `expo prebuild --platform ios` (#11 done) | BLOCKED-OWNER: needs an Apple Developer account for device/TestFlight builds (#42) |
| iPad | `supportsTablet: true` already; same centred column | BLOCKED-OWNER: same Apple account |
| Apple TV (tvOS) | Needs the react-native-tvos fork, a separate native target | NOT STARTED, needs an owner decision: a separate build line, plus an Apple account |
| Desktop / laptop | Expo web build of the app (`npm run web`, served at /app/ on staging) | READY: the Screen column caps at 960 px |
| Ads Manager on tablet/laptop | Web Ads Manager (vibeloop1 #300) in a browser | Owned by vibeloop1: tablet breakpoints requested |
| Admin panel on laptop/tablet | admin/ (Vite) has 1100/860 px breakpoints | READY |

## Multi-device sign-in
- Up to 5 accounts per device (`MAX_ACCOUNTS`). Each install has its own random device id (`lib/device.ts`, never a hardware id).
- Sessions are per device. Token rotation (#368) and sign-out-everywhere come from the server.

## Build commands (no spend: local builds only)
- Android APK: `cd mobile && APP_VARIANT=staging npx expo prebuild -p android && cd android && ./gradlew assembleRelease`
- Leave Android TV out: `ANDROID_TV=0` when running prebuild.
- Web/desktop: `cd mobile && npx expo export -p web` (use `EXPO_BASE_URL=/app` for staging).

## Not done here (honest list)
- tvOS target, landscape layouts for TV and tablet, and D-pad focus order on every screen (only the shared layout is done).
- Desktop installers (Electron/Mac app) are not planned. Desktop means the browser/PWA.
