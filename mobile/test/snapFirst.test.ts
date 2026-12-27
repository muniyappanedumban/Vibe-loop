import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { moodModes, HANDED, fitIn, handedIn, railAt, railOf, snapModes, snapOn, snapView } from '../src/lib/snapFirst';
const V = { on: true, closed: false, mode: 'story' as const, media: 0, words: false, all: false, handed: false, ready: true, text: false };
test('camera first is OFF until the switch is on, and then nothing stands before the camera', () => {
  assert.equal(snapOn({}), false); assert.equal(snapOn({ snapFirst: 'yes' }), false); assert.equal(snapOn({ snapFirst: true }), true);
  assert.equal(snapView({ ...V, on: false }), 'page'); assert.equal(snapView(V), 'camera'); assert.equal(snapView({ ...V, mode: 'post' }), 'camera');
});
test('the age question, a draft and something handed in come before the camera', () => {
  assert.equal(snapView({ ...V, closed: true }), 'page'); assert.equal(snapView({ ...V, closed: true, media: 1 }), 'page'); assert.equal(snapView({ ...V, ready: false }), 'page'); assert.equal(snapView({ ...V, handed: true }), 'page');
  for (const k of HANDED) assert.equal(handedIn({ [k]: 'x' }), true, k); assert.equal(handedIn({ mode: 'story', pick: 'all', camera: true }), false); assert.equal(handedIn(undefined), false);
});
test('a picture fills the screen; words alone make a story; a written post keeps its page', () => {
  assert.equal(snapView({ ...V, media: 2, handed: true }), 'picture'); assert.equal(snapView({ ...V, words: true }), 'picture'); assert.equal(snapView({ ...V, text: true }), 'picture');
  assert.equal(snapView({ ...V, mode: 'thought' }), 'page'); assert.equal(snapView({ ...V, mode: 'post', text: true }), 'page'); assert.equal(snapView({ ...V, media: 1, all: true }), 'page');
});
test('one row: lenses left, plain in the middle, looks right, locked ones not there', () => {
  const r = railOf([{ key: 'none', name: 'Original' }, { key: 'a', name: 'A', amt: 0.7 }, { key: 'b', name: 'B', locked: true }], [{ id: 'l1', name: 'L1' }, { id: 'l2', name: 'L2' }], 'Plain');
  assert.deepEqual(r.map(x => x.key), ['l2', 'l1', 'none', 'a']); assert.equal(r[3].amt, 0.7); assert.equal(railAt(149, 74, 4), 2); assert.equal(railAt(-50, 74, 4), 0); assert.equal(railAt(9999, 74, 4), 3);
});
test('what this phone or the admin does not have is not offered', () => { assert.deepEqual(snapModes({ live: false, film: false }), ['story', 'post', 'words']); assert.equal(snapModes({ live: true, film: true }).length, 5); });
test('the whole picture is seen: nothing is cut off that will be shared', () => { assert.deepEqual(fitIn(390, 844, 4000, 3000), { w: 390, h: 293 }); assert.deepEqual(fitIn(390, 844, 1080, 2337), { w: 390, h: 844 }); assert.deepEqual(fitIn(390, 844), { w: 390, h: 844 }); });
test('one way to send: the camera pages never call the server', () => { for (const f of ['SnapCamera', 'SnapReview']) assert.ok(!/call<|uploadMedia|\/sparks|\/posts/.test(readFileSync(`src/components/${f}.tsx`, 'utf8')), f); });
test('a Mood opens the same camera, with only the ways the admin allows', () => {
  assert.deepEqual(moodModes({ photo: true, video: true, voice: true, film: true }), ['mood', 'clip', 'words', 'voice']);
  assert.deepEqual(moodModes({ photo: true, video: true, voice: true, film: false }), ['mood', 'words', 'voice']);
  assert.deepEqual(moodModes({ photo: false, video: false, voice: false, film: true }), ['words']);
});
// The newer lens groups (flat drawings, solid-looking, tints) in the two places a lens is picked.
test('every group of lenses has a door next to the plain camera, and one group changes nothing', async () => {
  const { doorsFirst, lensJumps } = await import('../src/lib/snapFirst');
  const one = [{ id: 'a' }, { id: 'b' }, { id: 'c' }]; assert.deepEqual(lensJumps(one), []); assert.deepEqual(doorsFirst(one), one);
  const mix = [{ id: 'a' }, { id: 'b' }, { id: 'f1', family: 'flat' }, { id: 'f2', family: 'flat' }, { id: 'd1', family: 'deep' }, { id: 't1', family: 'tint' }, { id: 't2', family: 'tint' }];
  assert.deepEqual(lensJumps(mix), [{ key: 'thirty', at: 0 }, { key: 'flat', at: 2 }, { key: 'deep', at: 4 }, { key: 'tint', at: 5 }]);
  const d = doorsFirst(mix).map(l => l.id); assert.deepEqual(d, ['a', 'f1', 'd1', 't1', 'b', 'f2', 't2']); assert.equal(new Set(d).size, mix.length);
  const rail = railOf([{ key: 'none', name: 'Original' }], doorsFirst(mix).map(l => ({ id: l.id, name: l.id })), 'Plain').map(i => i.key); const p = rail.indexOf('none');
  assert.deepEqual([rail[p - 1], rail[p - 2], rail[p - 3], rail[p - 4]], ['a', 'f1', 'd1', 't1']);      // the nearest tiles to the left of the plain camera
});
test('a lens outside the first thirty gets its own drawing in both rows, never the name only and never another lens', () => {
  const p = readFileSync('src/lib/lensPhoto.ts', 'utf8'), s = readFileSync('src/components/SnapCamera.tsx', 'utf8'), l = readFileSync('src/screens/LensCamera.tsx', 'utf8');
  assert.match(p, /export function lensTiles\(list: readonly Lens30\[\] = LENS30\)/); assert.match(p, /at: Object\.fromEntries\(list\.map\(\(l, i\) => \[l\.id, i\]\)\)/); assert.ok(!/LENS30\.length/.test(p), 'the picture is as large as its own list');
  assert.match(s, /m\.lensTiles\(lenses\)/); assert.match(s, /n = x\.lens \? tiles\?\.at\[x\.key\] \?\? -1 : -1/); assert.match(s, /railOf\(trueOn && !plain \? looks : \[\], doorsFirst\(lenses\)/);
  assert.match(l, /lensTiles\(list\)/); assert.match(l, /const n = tiles\?\.at\[item\.id\] \?\? -1/); assert.ok(!/LENS30/.test(s + l), 'neither row counts in the first thirty');
  assert.match(l, /jumps\.map\(j => \{ const on = j\.key === \(cur\.family \?\? 'thirty'\)/); assert.match(l, /onLayout=\{\(\) => toCur\(false\)\}/, 'the lens in use is brought to the middle once the row has a width'); assert.match(l, /\$t\(K \+ 'g_tint', 'Colour'\)/, 'not the camera\'s own word for its filters'); assert.match(l, /setId\(list\[j\.at\]\.id\)/); assert.match(l, /accessibilityRole="tab" accessibilityState=\{\{ selected: on \}\} accessibilityLabel=\{name\}/);
});
// Fault sent on from a web copy (27 Dec): without a camera, "Words" must still open the text box. Tried six ways in a browser without a camera and it did; these pin why.
test('Words opens the text box whether or not there is a camera', () => {
  const base = { on: true, closed: false, media: 0, all: false, handed: false, text: false };
  for (const ready of [true, false]) assert.equal(snapView({ ...base, mode: 'thought', words: false, ready }), 'page');      // a post in words: the page with its box, before the draft was even asked for
  assert.equal(snapView({ ...base, mode: 'story', words: true, ready: true }), 'picture');                                     // a story in words: the picture page with "Add words"
  const s = readFileSync('src/components/SnapCamera.tsx', 'utf8'), st = readFileSync('src/screens/Studio.tsx', 'utf8');
  const rail = s.indexOf('{ok ? <><Text accessibilityLiveRegion="polite"'), railEnd = s.indexOf('</View></> : null}', rail), tabs = s.indexOf('(modes ?? snapModes(');
  assert.ok(rail > 0 && railEnd > rail && tabs > railEnd, 'the row of ways is outside the part that needs a camera');
  assert.match(s, /onPress=\{\(\) => onMode\(m\)\} accessibilityRole="tab"/); assert.ok(!/disabled=\{!ok\}[^>]*accessibilityRole="tab"/.test(s));
  assert.match(st, /if \(m === 'words'\) \{ if \(mode === 'story'\) setSnapWords\(true\); else setMode\('thought'\); return; \}/);
});
