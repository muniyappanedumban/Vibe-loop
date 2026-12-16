// Config plugin: lets Android answer "is this app of ours installed?" for the addresses in src/lib/sisterApps.ts, and for no other app.
const { withAndroidManifest } = require('expo/config-plugins');
const LIST = ['nxaride'];
function apply(m, list = LIST) {
  const man = m.manifest; man.queries = man.queries || [{}]; const q = man.queries[0]; q.intent = q.intent || [];
  for (const s of list) if (!q.intent.some(i => i.data?.some(d => d.$['android:scheme'] === s))) q.intent.push({ action: [{ $: { 'android:name': 'android.intent.action.VIEW' } }], data: [{ $: { 'android:scheme': s } }] });
  return m;
}
module.exports = config => withAndroidManifest(config, c => { c.modResults = apply(c.modResults); return c; });
module.exports._test = { apply };
