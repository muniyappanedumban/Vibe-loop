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
