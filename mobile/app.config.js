// Builds the app config from app.json, switched by APP_VARIANT:
//   APP_VARIANT=staging     -> "LoopVib Staging", package app.vibeloop.mobile.staging (installs next to prod)
//   APP_VARIANT=production  -> "LoopVib",         package app.vibeloop.mobile
// The app ID is the first one again, app.vibeloop.mobile (owner, 14 Dec 2026: use the existing Firebase, SMS and payment set-up for now); the name people read is LoopVib.
// A published app's ID can never change, so the last word on it comes before the first Play upload.
// (unset = production names; local dev keeps using mobile/.env for EXPO_PUBLIC_API_URL)
// ANDROID_VERSION_CODE (CI run number) must increase with every build for updates to install.
const fs = require('fs');
const IS_STAGING = process.env.APP_VARIANT === 'staging';
const IS_ADS = process.env.APP_VARIANT === 'ads';      // Ads Manager app for advertisers (src/ads/AdsRoot.tsx)
if (IS_ADS) process.env.EXPO_PUBLIC_APP_VARIANT = 'ads';      // index.ts reads this one at bundle time: one setting, both places
// §18 deep links: the public site host (e.g. the staging site host) comes from the build env, never hard-coded here.
// Unset = no App Links / universal links (the loopvib:// and vibeloop:// schemes still work). The server's /links/resolve decides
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
// Android push needs this app ID in google-services.json (the owner adds the app in Firebase and downloads the file). Gradle stops when
// the file lacks the ID, so a build without it leaves the file out: the app works, push doesn't. A production build is refused instead.
const hasFirebase = (pkg, file = `${__dirname}/google-services.json`) => fs.existsSync(file) &&
  (JSON.parse(fs.readFileSync(file, 'utf8')).client || []).some(c => c.client_info?.android_client_info?.package_name === pkg);
function googleFile(pkg) {
  if (hasFirebase(pkg)) return { googleServicesFile: './google-services.json' };
  const why = `google-services.json has no entry for ${pkg}: add the Android app in Firebase and download the file again`;
  if (process.env.APP_VARIANT === 'production') throw new Error(why);
  if (IS_STAGING || IS_ADS) console.warn(`${why}. This build has no push.`);
  return { googleServicesFile: undefined };
}
// 21 Dec, first Play release: no "Hello RAJI" always-listening (rjiVoice247 is OFF) and no video playing in the background,
// so the Play build declares no microphone or media-playback foreground service (each needs its own Play form and video).
const plugins = (config) => config.plugins.filter(p => p !== './plugins/withRajiAlways').map(p => Array.isArray(p) && p[0] === 'expo-build-properties' && HTTPS_ONLY
  ? [p[0], { ...p[1], android: { ...(p[1].android || {}), usesCleartextTraffic: false } }]
  : Array.isArray(p) && p[0] === 'expo-video' ? [p[0], { ...p[1], supportsBackgroundPlayback: false }] : p);

module.exports = ({ config }) => { const androidId = IS_ADS ? 'app.vibeloop.ads' : IS_STAGING ? 'app.vibeloop.mobile.staging' : config.android.package; return {
  ...config,
  name: IS_ADS ? 'LoopVib Ads' : IS_STAGING ? 'LoopVib Staging' : config.name,
  android: {
    ...config.android,
    package: androidId,
    versionCode: Number(process.env.ANDROID_VERSION_CODE || config.android.versionCode),
    intentFilters: [...(config.android.intentFilters || []), ...LINK_FILTERS],
    ...googleFile(androidId),   // Firebase (FCM) config: push notifications
    // Draw-over-other-apps is pulled in by a dependency; LoopVib never needs it (Play policy review flag).
    // The step counter is only for My Day, so the Ads app does not ask for it.
    blockedPermissions: [...(config.android.blockedPermissions || []), 'android.permission.SYSTEM_ALERT_WINDOW', 'android.permission.ACTIVITY_RECOGNITION', 'android.permission.READ_CONTACTS', 'android.permission.FOREGROUND_SERVICE_MICROPHONE', 'android.permission.FOREGROUND_SERVICE_MEDIA_PLAYBACK'],      // 21 Dec, first Play release: step counter and contact picker are off, so Play gets no health or contacts permission
  },
  // iOS: ONE app (app.vibeloop.mobile) for staging and production (owner decision, 27 Nov 2026). Staging builds go to
  // TestFlight only and show as "LoopVib β" on the home screen; Android keeps the separate .staging package.
  ios: {
    ...config.ios,
    bundleIdentifier: IS_ADS ? 'app.vibeloop.ads' : config.ios.bundleIdentifier,
    ...(SITE_HOSTS.length ? { associatedDomains: [...(config.ios.associatedDomains || []), ...SITE_HOSTS.map(h => `applinks:${h}`)] } : {}),
    infoPlist: { ...(config.ios.infoPlist || {}), ...(IS_STAGING ? { CFBundleDisplayName: 'LoopVib β' } : {}) },
    ...(IOS_GOOGLE ? { googleServicesFile: IOS_GOOGLE } : {}),
  },
  plugins: [...plugins(config), './plugins/withReleaseSigning'],
  // Web build served under a sub-path (staging: https://admin-staging…/app/) — set EXPO_BASE_URL=/app for that export only.
  ...(process.env.EXPO_BASE_URL ? { experiments: { ...(config.experiments || {}), baseUrl: process.env.EXPO_BASE_URL } } : {}),
}; };
