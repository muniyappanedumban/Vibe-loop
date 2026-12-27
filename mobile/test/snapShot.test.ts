// One camera in every place (features.snapFirst, OFF): lib/snapShot.ts
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { answerShot, askShot, ownShot, shotModes, useShot } from '../src/lib/snapShot';
const src = (f: string) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');
test('off, no host on the screen, or a cut-out asked for: the phone\'s own camera, as before', () => {
  assert.equal(ownShot({ on: false, host: true, crop: false }), false); assert.equal(ownShot({ on: true, host: false, crop: false }), false);
  assert.equal(ownShot({ on: true, host: true, crop: true }), false); assert.equal(ownShot({ on: true, host: true, crop: false }), true);
  const m = src('lib/media.ts'); assert.match(m, /if \(source === 'camera' && ownShot\(\{ on: snapOn\(useConfig\.getState\(\)\.cfg\.features\), host: useShot\.getState\(\)\.host, crop: !!o\.aspect \}\)\)/);
});
test('only what the page allows can be taken', () => {
  assert.deepEqual(shotModes('images', true), ['photo']); assert.deepEqual(shotModes('videos', true), ['clip']); assert.deepEqual(shotModes('all', true), ['photo', 'clip']); assert.deepEqual(shotModes('all', false), ['photo']);
});
test('taken: the page gets it once; closed: it gets nothing; a late answer changes nothing', async () => {
  const a = askShot({ allow: 'images', maxSec: 60 }); const k = useShot.getState().open!.n; answerShot(k, { uri: 'file:///a.jpg', kind: 'image' });
  assert.deepEqual(await a, { uri: 'file:///a.jpg', kind: 'image' }); assert.equal(useShot.getState().open, null); answerShot(k, { uri: 'x', kind: 'image' }); assert.equal(useShot.getState().open, null);
  const b = askShot({ allow: 'all', maxSec: 30 }); answerShot(useShot.getState().open!.n, null); assert.equal(await b, null);
});
test('a second ask closes the first with nothing, and its late answer does not reach the second', async () => {
  const a = askShot({ allow: 'images', maxSec: 60 }); const ka = useShot.getState().open!.n; const b = askShot({ allow: 'images', maxSec: 60 }); assert.equal(await a, null);
  answerShot(ka, { uri: 'old', kind: 'image' }); assert.notEqual(useShot.getState().open, null); answerShot(useShot.getState().open!.n, { uri: 'new', kind: 'image' }); assert.equal((await b)!.uri, 'new');
});
test('the same limits as the phone\'s camera: the taken file goes through toPicked; the camera here never sends anything itself', () => {
  assert.match(src('lib/media.ts'), /return \[toPicked\(\{ uri: s\.uri, type: s\.kind,[^\n]*maxVid, maxBytes\)\];/);
  assert.ok(!/call<|uploadMedia|uploadPicked/.test(src('components/SnapShotHost.tsx'))); assert.match(src('components/SnapShotHost.tsx'), /plain noLenses/);
});
test('the camera without a page around it uses nothing that needs a page (it stood white on Android)', () => {
  const c = src('components/SnapCamera.tsx'); const view = c.slice(c.indexOf('export function SnapCameraView'));
  assert.ok(!/useIsFocused\(|useFocusEffect\(|useNavigation\(|useRoute\(|useCover\(|<LightStatusBar/.test(view)); assert.match(c, /export function SnapCamera\(p: Props\) \{ const focused = useIsFocused\(\); useCover\(\);/);
  for (const f of ['components/Lens.tsx', 'components/LookPicker.tsx', 'components/TrueLook.tsx', 'lib/motionEvent.tsx']) assert.ok(!/useIsFocused\(|useFocusEffect\(|useNavigation\(|useRoute\(/.test(src(f)), f);
});
