// Builds the app config from app.json, switched by APP_VARIANT:
//   APP_VARIANT=staging     -> "VibeLoop Staging", package app.vibeloop.mobile.staging (installs next to prod)
//   APP_VARIANT=production  -> "VibeLoop",         package app.vibeloop.mobile
// (unset = production names; local dev keeps using mobile/.env for EXPO_PUBLIC_API_URL)
// ANDROID_VERSION_CODE (CI run number) must increase with every build for updates to install.
const fs = require('fs');
const IS_STAGING = process.env.APP_VARIANT === 'staging';
const IS_ADS = process.env.APP_VARIANT === 'ads';      // Ads Manager app for advertisers (src/ads/AdsRoot.tsx)
if (IS_ADS) process.env.EXPO_PUBLIC_APP_VARIANT = 'ads';      // index.ts reads this one at bundle time: one setting, both places
// §18 deep links: the public site host (e.g. the staging site host) comes from the build env, never hard-coded here.
// Unset = no App Links / universal links (the vibeloop:// scheme still works). The server's /links/resolve decides
// what a link opens, and assetlinks.json / apple-app-site-association (ANDROID_SHA256 / IOS_APP_IDS) must match the build.
// Two hosts, comma separated, while the site answers on both its old and its new address. One filter per host: Android checks each on its own.
const SITE_HOSTS = (process.env.EXPO_PUBLIC_SITE_HOST || '').split(',').map(h => h.trim()).filter(Boolean);
const LINK_FILTERS = SITE_HOSTS.map(host => ({ action: 'VIEW', autoVerify: true, category: ['BROWSABLE', 'DEFAULT'],
  data: [{ scheme: 'https', host, pathPrefix: '/p/' }, { scheme: 'https', host, pathPrefix: '/@' }] }));
// iOS push via FCM: GoogleService-Info.plist from Firebase, used only if present (not committed).
const IOS_GOOGLE = fs.existsSync(`${__dirname}/GoogleService-Info.plist`) ? './GoogleService-Info.plist' : undefined;
// HTTPS-only builds (staging / production APKs) must not allow cleartext HTTP. Local dev against http://10.0.2.2 keeps it.
const HTTPS_ONLY = /^https:\/\//.test(process.env.EXPO_PUBLIC_API_URL || '');
// A staging/production build must point at a real https API: an APK built with a LAN or emulator address (e.g. http://192.168.x.x,
// 10.0.2.2, localhost) can never reach the server (vibeloop3 screenshot audit). Stop such a build instead of shipping it.
if ((process.env.APP_VARIANT === 'staging' || process.env.APP_VARIANT === 'production') && !HTTPS_ONLY)
  throw new Error(`APP_VARIANT=${process.env.APP_VARIANT} needs EXPO_PUBLIC_API_URL=https://… (got "${process.env.EXPO_PUBLIC_API_URL || ''}")`);
if (IS_ADS && !HTTPS_ONLY) throw new Error(`APP_VARIANT=ads needs EXPO_PUBLIC_API_URL=https://… (got "${process.env.EXPO_PUBLIC_API_URL || ''}")`);
const plugins = (config) => config.plugins.map(p => Array.isArray(p) && p[0] === 'expo-build-properties' && HTTPS_ONLY
  ? [p[0], { ...p[1], android: { ...(p[1].android || {}), usesCleartextTraffic: false } }] : p);

module.exports = ({ config }) => ({
  ...config,
  name: IS_ADS ? 'VibeLoop Ads' : IS_STAGING ? 'VibeLoop Staging' : config.name,
  android: {
    ...config.android,
    package: IS_ADS ? 'app.vibeloop.ads' : IS_STAGING ? 'app.vibeloop.mobile.staging' : config.android.package,
    versionCode: Number(process.env.ANDROID_VERSION_CODE || config.android.versionCode),
    intentFilters: [...(config.android.intentFilters || []), ...LINK_FILTERS],
    googleServicesFile: './google-services.json',   // Firebase (FCM) config for both app IDs — push notifications
    // Draw-over-other-apps is pulled in by a dependency; VibeLoop never needs it (Play policy review flag).
    blockedPermissions: [...(config.android.blockedPermissions || []), 'android.permission.SYSTEM_ALERT_WINDOW'],
  },
  // iOS: ONE app (app.vibeloop.mobile) for staging and production (owner decision, 27 Nov 2026). Staging builds go to
  // TestFlight only and show as "VibeLoop β" on the home screen; Android keeps the separate .staging package.
  ios: {
    ...config.ios,
    bundleIdentifier: IS_ADS ? 'app.vibeloop.ads' : config.ios.bundleIdentifier,
    ...(SITE_HOSTS.length ? { associatedDomains: [...(config.ios.associatedDomains || []), ...SITE_HOSTS.map(h => `applinks:${h}`)] } : {}),
    infoPlist: { ...(config.ios.infoPlist || {}), ...(IS_STAGING ? { CFBundleDisplayName: 'VibeLoop β' } : {}) },
    ...(IOS_GOOGLE ? { googleServicesFile: IOS_GOOGLE } : {}),
  },
  plugins: [...plugins(config), './plugins/withReleaseSigning'],
  // Web build served under a sub-path (staging: https://admin-staging…/app/) — set EXPO_BASE_URL=/app for that export only.
  ...(process.env.EXPO_BASE_URL ? { experiments: { ...(config.experiments || {}), baseUrl: process.env.EXPO_BASE_URL } } : {}),
});
