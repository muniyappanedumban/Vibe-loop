// Builds the app config from app.json, switched by APP_VARIANT:
//   APP_VARIANT=staging     -> "VibeLoop Staging", package app.vibeloop.mobile.staging (installs next to prod)
//   APP_VARIANT=production  -> "VibeLoop",         package app.vibeloop.mobile
// (unset = production names; local dev keeps using mobile/.env for EXPO_PUBLIC_API_URL)
// ANDROID_VERSION_CODE (CI run number) must increase with every build for updates to install.
const fs = require('fs');
const IS_STAGING = process.env.APP_VARIANT === 'staging';
// iOS push (APNs via FCM): add GoogleService-Info.plist from Firebase (iOS apps for both bundle IDs) — used only if present.
const IOS_GOOGLE = fs.existsSync(`${__dirname}/GoogleService-Info${IS_STAGING ? '.staging' : ''}.plist`) ? `./GoogleService-Info${IS_STAGING ? '.staging' : ''}.plist` : undefined;

module.exports = ({ config }) => ({
  ...config,
  name: IS_STAGING ? 'VibeLoop Staging' : config.name,
  android: {
    ...config.android,
    package: IS_STAGING ? 'app.vibeloop.mobile.staging' : config.android.package,
    versionCode: Number(process.env.ANDROID_VERSION_CODE || config.android.versionCode),
    googleServicesFile: './google-services.json',   // Firebase (FCM) config for both app IDs — push notifications
  },
  ios: {
    ...config.ios,
    bundleIdentifier: IS_STAGING ? 'app.vibeloop.mobile.staging' : config.ios.bundleIdentifier,
    ...(IOS_GOOGLE ? { googleServicesFile: IOS_GOOGLE } : {}),
    // buildNumber: managed remotely by EAS (appVersionSource: remote, autoIncrement) — see eas.json
  },
  plugins: [...config.plugins, './plugins/withReleaseSigning'],
});
