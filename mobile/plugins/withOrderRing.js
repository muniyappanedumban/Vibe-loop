// Config plugin: orders that ring (server ring.py, features.shopRing OFF). Android only, no package: plugins/orderRing/VlRing.kt takes the push before expo-notifications does
// (its own service steps back: priority -1), and only for a push that says it rings. The full-screen permission is asked by the person's tap, never assumed (Android 14 and newer).
const fs = require('fs'); const path = require('path');
const { withAndroidManifest, withAppBuildGradle, withMainApplication, withDangerousMod } = require('expo/config-plugins');
const SRC = path.join(__dirname, 'orderRing', 'VlRing.kt');
const PERMS = ['android.permission.USE_FULL_SCREEN_INTENT', 'android.permission.VIBRATE', 'android.permission.POST_NOTIFICATIONS'];
// VlRing.kt names Firebase's own message class: expo-notifications keeps that library to itself, so the app asks for the same version.
const messaging = () => { const g = fs.readFileSync(path.join(path.dirname(require.resolve('expo-notifications/package.json')), 'android/build.gradle'), 'utf8'); const m = g.match(/com\.google\.firebase:firebase-messaging:[\w.]+/); if (!m) throw new Error('withOrderRing: expo-notifications names no firebase-messaging version'); return m[0]; };
const needs = (s, lib) => (s.includes(lib) ? s : s.replace(/^dependencies \{\n/m, d => `${d}    implementation("${lib}")      // orders that ring (plugins/withOrderRing.js)\n`));
const inPackage = (kt, id) => kt.replace(/^package [^\n]+/, `package ${id}`);
const register = s => (s.includes('VlRing.begin') ? s : s.replace(/super\.onCreate\(\)/, 'super.onCreate()\n    VlRing.begin(this)  // orders that ring: may a page fill the screen?'));
const theme = '@android:style/Theme.DeviceDefault.NoActionBar';
function manifest(m) {
  const man = m.manifest; man['uses-permission'] = man['uses-permission'] || [];
  for (const p of PERMS) if (!man['uses-permission'].some(x => x.$['android:name'] === p)) man['uses-permission'].push({ $: { 'android:name': p } });
  const app = man.application[0]; app.service = app.service || []; app.activity = app.activity || []; const has = (l, n) => l.some(x => x.$['android:name'] === n);
  if (!has(app.service, '.VlMessagingService')) app.service.push({ $: { 'android:name': '.VlMessagingService', 'android:exported': 'false' }, 'intent-filter': [{ action: [{ $: { 'android:name': 'com.google.firebase.MESSAGING_EVENT' } }] }] });
  if (!has(app.activity, '.VlRingActivity')) app.activity.push({ $: { 'android:name': '.VlRingActivity', 'android:exported': 'false', 'android:theme': theme, 'android:launchMode': 'singleInstance', 'android:taskAffinity': '', 'android:excludeFromRecents': 'true', 'android:showWhenLocked': 'true', 'android:turnScreenOn': 'true' } });
  if (!has(app.activity, '.VlRingSetupActivity')) app.activity.push({ $: { 'android:name': '.VlRingSetupActivity', 'android:exported': 'false', 'android:theme': '@android:style/Theme.Translucent.NoTitleBar', 'android:noHistory': 'true', 'android:excludeFromRecents': 'true' },
    'intent-filter': [{ action: [{ $: { 'android:name': 'android.intent.action.VIEW' } }], category: [{ $: { 'android:name': 'android.intent.category.DEFAULT' } }], data: [{ $: { 'android:scheme': 'loopvibring' } }] }] });
  return m;
}
module.exports = config => {
  config = withAndroidManifest(config, c => { c.modResults = manifest(c.modResults); return c; });
  config = withAppBuildGradle(config, c => { c.modResults.contents = needs(c.modResults.contents, messaging()); return c; });
  config = withMainApplication(config, c => { c.modResults.contents = register(c.modResults.contents); return c; });
  return withDangerousMod(config, ['android', async c => {
    const id = c.android?.package || 'app.loopvib.mobile'; const dir = path.join(c.modRequest.platformProjectRoot, 'app/src/main/java', id.replace(/\./g, '/')); fs.mkdirSync(dir, { recursive: true });
    fs.writeFileSync(path.join(dir, 'VlRing.kt'), inPackage(fs.readFileSync(SRC, 'utf8'), id)); return c;
  }]);
};
module.exports._test = { manifest, register, inPackage, needs, PERMS };
