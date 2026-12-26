// People speak to RAJI in their own language, and a phone that can't hear it says so with a way on (26 Dec: "Listening" used to stay for ever).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { RAJI_LANGS, deafOf, gotLang, langName, speakLang, wayOn } from '../src/lib/speechLang.ts';
const src = (p: string) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');
test('the language: the person’s own choice, then the language the app is shown in, then English', () => {
  assert.equal(speakLang('ta-IN', 'en'), 'ta-IN'); assert.equal(speakLang('ta-IN', 'hi'), 'ta-IN');
  assert.equal(speakLang('en-IN', 'ta'), 'ta-IN'); assert.equal(speakLang(null, 'hi'), 'hi-IN'); assert.equal(speakLang(undefined, 'en'), 'en-IN');
  assert.equal(speakLang('en-IN', 'xx'), 'en-IN');      // a language RAJI has no voice for
  assert.equal(RAJI_LANGS.length, 11); assert.equal(new Set(RAJI_LANGS.map(x => x[0])).size, 11); assert.equal(langName('ta-IN'), 'தமிழ்'); assert.equal(langName('xx-IN'), null);
});
test('only a real reason stops the listening; a pause, noise or a busy microphone does not', () => {
  assert.equal(deafOf('language-not-supported'), 'language'); assert.equal(deafOf('service-not-allowed'), 'language'); assert.equal(deafOf('not-allowed'), 'microphone');
  for (const x of ['no-speech', 'aborted', 'busy', 'network', 'audio-capture', undefined]) assert.equal(deafOf(x), null);
});
test('what a phone can do about it: a newer Android downloads the language, an iPhone has a page, an older Android has neither', () => {
  assert.equal(wayOn('android', 33), 'get'); assert.equal(wayOn('android', 32), 'type'); assert.equal(wayOn('ios', 26), 'settings'); assert.equal(wayOn('android', NaN), 'type');
  assert.equal(gotLang('download_success'), 'ready'); assert.equal(gotLang('opened_dialog'), 'soon'); assert.equal(gotLang('download_scheduled'), 'soon'); assert.equal(gotLang(null), 'no');
});
test('every place where people speak to RAJI uses it, and none has English written in', () => {
  const ask = src('screens/RajiAsk.tsx'), talk = src('screens/RajiTalk.tsx'), hold = src('lib/holdToTalk.ts'), hear = src('components/RajiCallLayer.tsx'), find = src('components/SpeakToSearch.tsx');
  for (const [n, s] of [['ask', ask], ['talk', talk], ['find', find]] as const) assert.match(s, /helpHear\(/, n);
  assert.doesNotMatch(ask, /useHoldToTalk\('en-IN'/); assert.match(ask, /speakLang\(own, useShownLang\(\)\)/); assert.match(talk, /speakLang\(mine\?\.lang, useShownLang\(\)\)/);
  assert.match(hold, /bad\.current\(deafOf\(e\?\.error\)\)/); assert.match(hear, /db\.current\?\.\(why\)/); assert.match(src('screens/RjiAi.tsx'), /RAJI_LANGS\.map/);
  assert.match(src('lib/hearHelp.ts'), /androidTriggerOfflineModelDownload\(\{ locale: lang \}\)/); assert.match(talk, /requiresOnDeviceRecognition|No sound leaves the phone/);
});
test('Talk to RAJI: one tap to begin, settings are read again on the way back, and a page that did not load can be tried again', () => {
  const s = src('screens/RajiTalk.tsx'); assert.match(s, /useFocusEffect\(useCallback\(\(\) => \{ if \(on\) load\(\); \}, \[on\]\)\)/);
  assert.match(s, /switches: \{ voice: true, microphone: true \}/); assert.match(s, /!mine \? \(err \? <Btn title=\{\$t\('app\.screens\.RajiTalk\.retry'/); assert.match(s, /<RajiWait first=\{says\}/);
});
