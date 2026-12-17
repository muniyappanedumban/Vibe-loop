// Config plugin: lets Android answer "is this app of ours installed?" for the addresses and the app names in src/lib/sisterApps.ts, and for no other app.
const { withAndroidManifest } = require('expo/config-plugins');
const LIST = ['nxaride'];
const PACKAGES = ['com.dendo.update.user', 'com.dendo.update.store', 'com.dendo.update.delivery', 'com.nexaride.userapp', 'com.nexadriver'];
function apply(m, list = LIST, packages = PACKAGES) {
  const man = m.manifest; man.queries = man.queries || [{}]; const q = man.queries[0]; q.intent = q.intent || [];
  for (const s of list) if (!q.intent.some(i => i.data?.some(d => d.$['android:scheme'] === s))) q.intent.push({ action: [{ $: { 'android:name': 'android.intent.action.VIEW' } }], data: [{ $: { 'android:scheme': s } }] });
  q.package = q.package || []; for (const p of packages) if (!q.package.some(x => x.$['android:name'] === p)) q.package.push({ $: { 'android:name': p } });
  return m;
}
module.exports = config => withAndroidManifest(config, c => { c.modResults = apply(c.modResults); return c; });
module.exports._test = { apply };
