// Android TV (vlq #353): the same APK shows in the TV launcher. Adds the LEANBACK_LAUNCHER category, says touch and
// leanback are optional (so phones and TVs both install it) and points at a TV banner. Opt out with ANDROID_TV=0.
const { withAndroidManifest } = require('@expo/config-plugins');

module.exports = function withAndroidTV(config) {
  if (process.env.ANDROID_TV === '0') return config;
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
