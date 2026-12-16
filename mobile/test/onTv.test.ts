// A film on the TV: what may leave the phone, and that the part stays quiet until it is asked for.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { mayCast, onPlay, typeOf } from '../src/lib/tvRules.ts';
const it = { key: 'a', uri: 'https://x.test/media/a.mp4', title: 'A', kind: 'video' as const }, read = (p: string) => readFileSync(new URL('../' + p, import.meta.url), 'utf8');

test('only a file that opens for everybody goes to a TV', () => {
  assert.equal(mayCast(it, it.uri, false), true); assert.equal(mayCast(it, it.uri, true), false); assert.equal(mayCast({ ...it, hush: true }, it.uri, false), false);
  assert.equal(mayCast({ ...it, phone: true }, 'file:///a.mp4', false), false); assert.equal(mayCast(it, 'content://a/1', false), false);
});
test('the kind of file is told from its name', () => { assert.equal(typeOf('https://x/a.webm?s=1', 'video'), 'video/webm'); assert.equal(typeOf('https://x/a.mp3', 'audio'), 'audio/mpeg'); assert.equal(typeOf('https://x/a', 'video'), 'video/mp4'); });
test('play goes on with the same film and sends another one', () => { assert.equal(onPlay('u', 'paused', 'u'), 'play'); assert.equal(onPlay('u', 'ended', 'u'), 'load'); assert.equal(onPlay('u', 'playing', 'v'), 'load'); assert.equal(onPlay(null, 'idle', 'u'), 'load'); });
test('no TV is looked for at the start of the app, and the phone part is joined', () => {
  const k = read('modules/loopvib-tv/android/src/main/java/app/loopvib/tv/LoopvibTvModule.kt'); assert.doesNotMatch(k, /OnCreate|OnStartObserving/); assert.match(k, /Name\("LoopvibTv"\)/);
  assert.match(read('modules/loopvib-tv/android/src/main/AndroidManifest.xml'), /OPTIONS_PROVIDER_CLASS_NAME" android:value="app\.loopvib\.tv\.TvOptions"/);
  assert.match(read('src/components/PlayerHost.tsx'), /c\.tv && prefs\.tv && tvFits\(it\)/);
});
