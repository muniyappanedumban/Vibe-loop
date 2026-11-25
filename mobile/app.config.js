// Builds the app config from app.json, switched by APP_VARIANT:
//   APP_VARIANT=staging     -> "VibeLoop Staging", package app.vibeloop.mobile.staging (installs next to prod)
//   APP_VARIANT=production  -> "VibeLoop",         package app.vibeloop.mobile
// (unset = production names; local dev keeps using mobile/.env for EXPO_PUBLIC_API_URL)
// ANDROID_VERSION_CODE (CI run number) must increase with every build for updates to install.
const IS_STAGING = process.env.APP_VARIANT === 'staging';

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
  },
  plugins: [...config.plugins, './plugins/withReleaseSigning'],
  // Web build served under a sub-path (staging: https://admin-staging…/app/) — set EXPO_BASE_URL=/app for that export only.
  ...(process.env.EXPO_BASE_URL ? { experiments: { ...(config.experiments || {}), baseUrl: process.env.EXPO_BASE_URL } } : {}),
});
