// Builds the app config from app.json, switched by APP_VARIANT:
//   APP_VARIANT=staging     -> "VibeLoop Staging", package app.vibeloop.mobile.staging (installs next to prod)
//   APP_VARIANT=production  -> "VibeLoop",         package app.vibeloop.mobile
// (unset = production names; local dev keeps using mobile/.env for EXPO_PUBLIC_API_URL)
// ANDROID_VERSION_CODE (CI run number) must increase with every build for updates to install.
const fs = require('fs');
const IS_STAGING = process.env.APP_VARIANT === 'staging';
// iOS push via FCM: GoogleService-Info.plist from Firebase, used only if present (not committed).
const IOS_GOOGLE = fs.existsSync(`${__dirname}/GoogleService-Info.plist`) ? './GoogleService-Info.plist' : undefined;
// HTTPS-only builds (staging / production APKs) must not allow cleartext HTTP. Local dev against http://10.0.2.2 keeps it.
const HTTPS_ONLY = /^https:\/\//.test(process.env.EXPO_PUBLIC_API_URL || '');
const plugins = (config) => config.plugins.map(p => Array.isArray(p) && p[0] === 'expo-build-properties' && HTTPS_ONLY
  ? [p[0], { ...p[1], android: { ...(p[1].android || {}), usesCleartextTraffic: false } }] : p);

module.exports = ({ config }) => ({
  ...config,
  name: IS_STAGING ? 'VibeLoop Staging' : config.name,
  android: {
    ...config.android,
    package: IS_STAGING ? 'app.vibeloop.mobile.staging' : config.android.package,
    versionCode: Number(process.env.ANDROID_VERSION_CODE || config.android.versionCode),
    googleServicesFile: './google-services.json',   // Firebase (FCM) config for both app IDs — push notifications
    // Draw-over-other-apps is pulled in by a dependency; VibeLoop never needs it (Play policy review flag).
    blockedPermissions: [...(config.android.blockedPermissions || []), 'android.permission.SYSTEM_ALERT_WINDOW'],
  },
  // iOS: ONE app (app.vibeloop.mobile) for staging and production (owner decision, 27 Nov 2026). Staging builds go to
  // TestFlight only and show as "VibeLoop β" on the home screen; Android keeps the separate .staging package.
  ios: {
    ...config.ios,
    bundleIdentifier: config.ios.bundleIdentifier,
    infoPlist: { ...(config.ios.infoPlist || {}), ...(IS_STAGING ? { CFBundleDisplayName: 'VibeLoop β' } : {}),
      // iPhone stays portrait; iPad rotates (app.json orientation is "default" so tablets/TV can use landscape)
      UISupportedInterfaceOrientations: ['UIInterfaceOrientationPortrait'],
      'UISupportedInterfaceOrientations~ipad': ['UIInterfaceOrientationPortrait', 'UIInterfaceOrientationPortraitUpsideDown', 'UIInterfaceOrientationLandscapeLeft', 'UIInterfaceOrientationLandscapeRight'] },
    ...(IOS_GOOGLE ? { googleServicesFile: IOS_GOOGLE } : {}),
  },
  plugins: [...plugins(config), './plugins/withReleaseSigning', './plugins/withAndroidTV'],
  // Web build served under a sub-path (staging: https://admin-staging…/app/) — set EXPO_BASE_URL=/app for that export only.
  ...(process.env.EXPO_BASE_URL ? { experiments: { ...(config.experiments || {}), baseUrl: process.env.EXPO_BASE_URL } } : {}),
});
