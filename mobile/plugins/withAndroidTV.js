// Android TV (vlq #353): the same APK shows in the TV launcher. Adds the LEANBACK_LAUNCHER category, says touch and
// leanback are optional (so phones and TVs both install it) and points at a TV banner. Opt out with ANDROID_TV=0.
// Orientation (vibeloop2, TV/tablet pass): the manifest no longer hard-locks portrait. MainActivity locks PHONES to portrait
// at start-up (smallest width < 600dp, not a TV); tablets and TVs follow the device (landscape on TV).
const { withAndroidManifest, withMainActivity } = require('@expo/config-plugins');

const MARK = '// vibeloop: per-device orientation';
const KOTLIN = `
    ${MARK}
    val ui = getSystemService(android.content.Context.UI_MODE_SERVICE) as android.app.UiModeManager
    val isTv = ui.currentModeType == android.content.res.Configuration.UI_MODE_TYPE_TELEVISION
    if (!isTv && resources.configuration.smallestScreenWidthDp < 600) {
      requestedOrientation = android.content.pm.ActivityInfo.SCREEN_ORIENTATION_PORTRAIT
    }`;

function withOrientation(config) {
  config = withAndroidManifest(config, (c) => {
    const app = c.modResults.manifest.application?.[0];
    const main = (app?.activity || []).find((a) => a.$['android:name'] === '.MainActivity');
    if (main) main.$['android:screenOrientation'] = 'unspecified';
    return c;
  });
  return withMainActivity(config, (c) => {
    let src = c.modResults.contents;
    if (c.modResults.language !== 'kt' || src.includes(MARK)) return c;
    // Insert right after super.onCreate(...) in onCreate (Expo SDK templates call super.onCreate(null)).
    src = src.replace(/(super\.onCreate\([^)]*\))/, `$1${KOTLIN}`);
    c.modResults.contents = src; return c;
  });
}

module.exports = function withAndroidTV(config) {
  if (process.env.ANDROID_TV === '0') return config;
  config = withOrientation(config);
  return withAndroidManifest(config, (c) => {
    const m = c.modResults.manifest;
    m['uses-feature'] = m['uses-feature'] || [];
    for (const name of ['android.hardware.touchscreen', 'android.software.leanback']) {
      if (!m['uses-feature'].some((f) => f.$['android:name'] === name)) m['uses-feature'].push({ $: { 'android:name': name, 'android:required': 'false' } });
    }
    const app = m.application?.[0]; if (!app) return c;
    app.$['android:banner'] = app.$['android:banner'] || '@mipmap/ic_launcher';
    const main = (app.activity || []).find((a) => a.$['android:name'] === '.MainActivity');
    const filt = main?.['intent-filter']?.find((f) => (f.action || []).some((a) => a.$['android:name'] === 'android.intent.action.MAIN'));
    if (filt) {
      filt.category = filt.category || [];
      if (!filt.category.some((x) => x.$['android:name'] === 'android.intent.category.LEANBACK_LAUNCHER')) filt.category.push({ $: { 'android:name': 'android.intent.category.LEANBACK_LAUNCHER' } });
    }
    return c;
  });
};
