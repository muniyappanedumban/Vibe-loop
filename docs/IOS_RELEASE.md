# iOS release (Orchard)

Pipeline: GitHub Actions → **EAS Build** (Expo's macOS cloud, Expo account `dendo2462`, project `vibeloop`) →
App Store Connect → **TestFlight**. Profiles in `mobile/eas.json`: `staging` (bundle `app.vibeloop.mobile.staging`,
"VibeLoop Staging", staging API) and `production` (`app.vibeloop.mobile`). Build numbers auto-increment on EAS.

## One-time setup (owner)
1. **Apple Developer Program** membership (USD 99/yr) for the Dendo organisation.
2. In **App Store Connect** create two apps: "VibeLoop Staging" (`app.vibeloop.mobile.staging`) and "VibeLoop"
   (`app.vibeloop.mobile`). Put each app's numeric Apple ID into `mobile/eas.json` → `submit.<profile>.ios.ascAppId`.
3. App Store Connect → Users and Access → **Integrations → App Store Connect API** → create a key (role App Manager).
   In expo.dev → project → Credentials → iOS, upload that key (EAS then creates certificates + provisioning profiles).
4. **Push on iOS:** Firebase → add iOS apps for both bundle IDs → download `GoogleService-Info.plist` →
   save as `mobile/GoogleService-Info.plist` (production) and `mobile/GoogleService-Info.staging.plist`; in Firebase
   Cloud Messaging upload the APNs key (Apple Developer → Keys → APNs). `app.config.js` picks the files up automatically.
5. expo.dev → Account settings → **Access tokens** → create one → GitHub repo secret **`EXPO_TOKEN`**.

## Run
GitHub → Actions → **iOS build** → Run workflow → profile `staging` → testers install from TestFlight.

## Notes
- Export compliance: Hush uses end-to-end encryption (NaCl). When App Store Connect asks, answer that the app uses
  standard encryption; set `ios.infoPlist.ITSAppUsesNonExemptEncryption` accordingly once decided.
- Calls on iOS need the camera/microphone strings (already provided by the Expo plugins) and VoIP push is not used.
