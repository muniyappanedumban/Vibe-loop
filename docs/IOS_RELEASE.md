# iOS staging → TestFlight

Owner decisions (27 Nov 2026): **one iOS app**, bundle `app.vibeloop.mobile`, for staging and production. Staging builds go to
**TestFlight only** and show as **"VibeLoop β"**. Android keeps the separate `app.vibeloop.mobile.staging` package.
Credentials stay in the owner's private keys folder (`~/Desktop/VibeLoop-Keys`). **No credentials in the repo or in GitHub
secrets.** Builds run from the owner's Mac with `deploy/ios/build-testflight.sh` (EAS Build on Expo's macOS builders, then
EAS Submit to App Store Connect). GitHub Actions is not used for iOS.

## What is in the repo
- `mobile/eas.json`: profiles `staging` (staging API, auto-increment build number) and `production`.
- `mobile/app.config.js`: iOS bundle `app.vibeloop.mobile` for both; staging display name "VibeLoop β".
- `mobile/app.json`: Face ID usage string (`NSFaceIDUsageDescription`), via the expo-local-authentication plugin.
- `deploy/ios/build-testflight.sh`: reads the Expo token and the App Store Connect API key from the keys folder at run time.

## Before the first build (owner)
1. App Store Connect → Apps → **+** → new app "VibeLoop", bundle `app.vibeloop.mobile`. Put its numeric Apple ID in
   `mobile/eas.json` → `submit.staging.ios.ascAppId` (and production).
2. Move the APNs key `AuthKey_B27MVSCSB5.p8` from Downloads into `~/Desktop/VibeLoop-Keys/apple/`. Then, for iOS push,
   add the iOS app in Firebase, upload that APNs key there, and save `GoogleService-Info.plist` into `mobile/` (it is
   git-ignored and picked up automatically).
3. Export compliance: Hush has end-to-end encryption code (NaCl) for 1:1 text; on phones no key could be made as of 29 Nov 2026. App Store Connect asks about encryption on the first
   upload. Answering it, and setting `ITSAppUsesNonExemptEncryption`, is an owner/legal decision.
4. Run `export EXPO_ASC_ISSUER_ID=<Issuer ID from the keys README>` then `deploy/ios/build-testflight.sh`.

## Not done yet
iPhone/iPad layout QA, APNs end-to-end, CallKit/VoIP push (not used), Sign in with Apple (not needed: no third-party
logins), privacy manifest review, App Store privacy labels. See `docs/IOS_READINESS_AND_ACCEPTANCE.md`.
