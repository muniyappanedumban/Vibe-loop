import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('Silence unknown callers: setting defaults off, toggle sits in "Who can call me", a silent invite is labelled as silenced and never rings', () => {
  const prefs = __RFS('src/chat/hushPrefs.ts', 'utf8'); assert.match(prefs, /silenceUnknown: false,/);
  const hs = __RFS('src/chat/screens/HushSettings.tsx', 'utf8'); const i = hs.indexOf('Silence unknown callers');
  assert.ok(i > hs.indexOf('id="who-can-call"') && i < hs.indexOf('</CCard>', hs.indexOf('id="who-can-call"')));
  assert.match(hs, /value=\{st.settings.silenceUnknown === true\} onChange=\{v => patch\(\{ silenceUnknown: v \}\)\}/);
  const call = __RFS('src/chat/screens/Parity.tsx', 'utf8'); assert.match(call, /incoming\?\.silent === true \? \(cam \? \$t\('app\.chat\.screens\.Parity\.st_silenced_video', 'Silenced/);
  assert.doesNotMatch(call, /Vibration\.vibrate|ringtone/i);
});
