import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
test('Silence unknown callers: setting defaults off, toggle sits in "Who can call me", a silent invite is labelled as silenced and never rings', () => {
  const prefs = readFileSync('src/chat/hushPrefs.ts', 'utf8'); assert.match(prefs, /silenceUnknown: false,/);
  const hs = readFileSync('src/chat/screens/HushSettings.tsx', 'utf8'); const i = hs.indexOf('Silence unknown callers');
  assert.ok(i > hs.indexOf('id="who-can-call"') && i < hs.indexOf('</CCard>', hs.indexOf('id="who-can-call"')));
  assert.match(hs, /value=\{st.settings.silenceUnknown === true\} onChange=\{v => patch\(\{ silenceUnknown: v \}\)\}/);
  const call = readFileSync('src/chat/screens/Parity.tsx', 'utf8'); assert.match(call, /incoming\?\.silent === true \? `Silenced/);
  assert.doesNotMatch(call, /Vibration\.vibrate|ringtone/i);
});
