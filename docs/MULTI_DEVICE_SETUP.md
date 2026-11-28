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

## TV / tablet / desktop pass (vibeloop2, task/tv-tablet-vibeloop2)
- Orientation: app.json is no longer portrait-locked. Android `MainActivity` locks PHONES (smallest width < 600 dp, not a TV) to
  portrait at start; tablets and TVs follow the device, so TV runs landscape. iPhone stays portrait, iPad rotates (Info.plist).
  Checked with `expo prebuild`: the Kotlin hook and `screenOrientation="unspecified"` are generated.
- D-pad / keyboard focus: buttons, cards, rows, chips and both tab bars are focusable with a visible ring (`useFocusRing`,
  `FocusPressable` in lib/motion.tsx). Touch never shows the ring. Back uses the system Back key (TV remote).
- Two-pane Hush: on wide tablets/TV/desktop (`twoPane`, ≥ 900 px) the Hush chat list and the open chat sit side by side.
- Desktop web shortcuts (lib/keyboard.ts): Esc back · / search · Alt+1..9 switch tabs. Ignored while typing.

## Not done (honest list)
- NOT TESTED on a real TV, tablet or TV emulator yet — needs a new APK build plus an Android TV AVD.
- Per-screen D-pad focus ORDER (e.g. feed rows, reels) is the platform default; no custom nextFocus wiring yet.
- Explore grid: 3 columns on phone, 4 on tablet, 5 on TV/desktop (focusable tiles). Home feed and reels remain one column.
- tvOS target. Desktop installers (Electron/Mac app) are not planned. Desktop means the browser/PWA.
