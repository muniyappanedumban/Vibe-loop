// Owner 27 Dec, 18:45: no childish frames, a clean Videos page whose face and name open the profile, small Moods rows with what was missing, a photo that is never just black.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
import { moodRows, stillOpen, withOpened } from '../src/chat/inbox.ts';
const read = (p: string) => fs.readFileSync(new URL(p, import.meta.url), 'utf8');
const m = (id: string, by: string, at: number, seen?: boolean) => ({ id, by: by === 'me' ? 'me' : { id: by }, at, seen });
test('one row a person: new people first, a tap opens the first new Mood, mine are not there', () => {
  const r = moodRows([m('a1', 'a', 10, true), m('b1', 'b', 50, true), m('a2', 'a', 30), m('a3', 'a', 20), m('x', 'me', 99), m('y', 'u1', 98)], 'u1');
  assert.deepEqual(r.map(x => [x.id, x.all.map(s => s.id).join(), x.fresh, x.open.id, x.last.id]), [['a', 'a1,a3,a2', 2, 'a3', 'a2'], ['b', 'b1', 0, 'b1', 'b1']]);
  assert.equal(moodRows([m('q', 'a', 1)], null)[0].fresh, 1, 'a server that does not say: new'); assert.deepEqual(moodRows([], 'u1'), []);
});
test('both Moods pages draw the one list', () => {
  for (const p of ['UpdatesSimple', 'People']) assert.match(read(`../src/chat/screens/${p}.tsx`), /<MyMoodRow [^\n]*\n?[^]{0,200}<MoodPeople /, p);
});
test('Lensbox: the photo has its own place after the camera, at screen size, and says so when it cannot be shown', () => {
  const s = read('../src/chat/screens/Parity.tsx'); const cam = s.indexOf('{shot ? null : <Cam.CameraView'), pic = s.indexOf('{shot ? <ShotPic'); assert.ok(cam > 0 && pic > cam);
  const own = s.slice(s.indexOf('function ShotPic'), s.indexOf('function ShutterFlash')); assert.match(own, /resizeMethod="resize"/); assert.match(own, /photo_not_shown/); assert.match(own, /n > 1/);
  assert.match(s, /style=\{\[lc\.again/); assert.doesNotMatch(s, /Parity\.retake", "Retake"\)\} kind="ghost"/);
});
test('Videos: the face and the name open the profile, and pause stands at the top, not in the column', () => {
  const s = read('../src/screens/Social.tsx'); const row = s.slice(s.indexOf('the face and the name open the profile'), s.indexOf('glow.follow_from_flick'));
  assert.match(row, /onPress=\{\(\) => openAuthor\(p\)\}/); assert.match(row, /<Avatar /); assert.match(row, /c\.handle/); assert.match(s, /style=\{\[s\.topBtn/); assert.doesNotMatch(s, /\[\{ i: stopped === p\.id/);
});
test('a Mood opened on this phone is seen at once, for that account only, also when the server keeps no line of it', () => {
  const list = [m('a1', 'a', 10), m('a2', 'a', 20, true), m('b1', 'b', 30)], ids = { 'u1:a1': 500, 'u2:b1': 500 };
  assert.deepEqual(withOpened(list, ids, 'u1').map(s => !!s.seen), [true, true, false]); assert.deepEqual(withOpened(list, ids, 'u2').map(s => !!s.seen), [false, true, true]);
  assert.deepEqual(withOpened(list, ids, null).map(s => !!s.seen), [false, true, false]); assert.equal(withOpened(list, {}, 'u1')[0], list[0], 'untouched rows are the same objects');
  assert.equal(moodRows(withOpened(list, ids, 'u1'), 'u1').find(r => r.id === 'a')!.fresh, 0); assert.deepEqual(stillOpen({ x: 5, y: 50 }, 10), { y: 50 }, 'an ended Mood is forgotten');
  assert.match(read('../src/chat/MoodPeople.tsx'), /moodRows\(withOpened\(list, opened, me\), me\)/); assert.match(read('../src/chat/screens/Mood.tsx'), /!mine\) useMoodsOpened\.getState\(\)\.open\(/);
  assert.doesNotMatch(read('../src/chat/moodsOpened.ts'), /call\(|fetch\(/, 'kept on the phone, never sent');
});
test('Lensbox: a camera refused for good leads to the phone settings, not to a button that does nothing', () => {
  const s = read('../src/chat/screens/Parity.tsx'); const p = s.slice(s.indexOf('if (!perm?.granted) return'), s.indexOf('EM-13-036'));
  assert.match(p, /canAskAgain === false && Platform\.OS !== 'web' \? \$t\("app\.chat\.screens\.Parity\.open_settings_camera"/); assert.match(p, /Linking\.openSettings\(\)/); assert.match(p, /camera_in_settings/);
});
test('a locked look says why on a tap, and is still read as locked', () => {
  const s = read('../src/components/LookPicker.tsx'); assert.match(s, /if \(x\.locked\) \{ setSaid\(true\)/); assert.match(s, /locked_why/); assert.match(s, /accessibilityState=\{\{ checked: on, disabled: x\.locked \}\}/); assert.doesNotMatch(s, /disabled=\{x\.locked\}/);
});
test('more than 100 Moods: a page of older ones on a tap, never the same twice', () => {
  const s = read('../src/chat/useChat.ts'); assert.match(s, /loadOlderStatuses\(\): Promise<number>/); assert.match(s, /\/status\?before=\$\{at\}/); assert.match(s, /filter\(s => !ids\.has\(s\.id\)\)/);
  const p = read('../src/chat/MoodPeople.tsx'); assert.match(p, /all >= 100 && more \?/); assert.match(p, /setMore\(n >= 100\)/);
});
