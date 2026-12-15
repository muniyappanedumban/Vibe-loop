// Config plugin: "Hello RAJI" with the screen off (owner OK 15 Dec, rjiVoice247 OFF). Android only: microphone foreground-service
// permissions and Notifee's service marked foregroundServiceType="microphone", so Android shows the ongoing "RAJI is listening" notice.
const { withAndroidManifest } = require('expo/config-plugins');
const PERMS = ['android.permission.RECORD_AUDIO', 'android.permission.FOREGROUND_SERVICE', 'android.permission.FOREGROUND_SERVICE_MICROPHONE', 'android.permission.POST_NOTIFICATIONS'];
const SERVICE = 'app.notifee.core.ForegroundService';
function apply(m) {
  const man = m.manifest; man['uses-permission'] = man['uses-permission'] || [];
  for (const p of PERMS) if (!man['uses-permission'].some(x => x.$['android:name'] === p)) man['uses-permission'].push({ $: { 'android:name': p } });
  const app = man.application[0]; app.service = app.service || []; man.$['xmlns:tools'] = man.$['xmlns:tools'] || 'http://schemas.android.com/tools';
  let s = app.service.find(x => x.$['android:name'] === SERVICE);
  if (!s) { s = { $: { 'android:name': SERVICE } }; app.service.push(s); }
  s.$['android:foregroundServiceType'] = 'microphone'; s.$['tools:replace'] = 'android:foregroundServiceType'; return m;
}
module.exports = config => withAndroidManifest(config, c => { c.modResults = apply(c.modResults); return c; });
module.exports._test = { apply, PERMS, SERVICE };
