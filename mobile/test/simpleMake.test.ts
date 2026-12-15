import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { makeKinds, opensGallery, startOf } from '../src/lib/simpleMake';
import { SIMPLE_CREATE } from '../src/lib/simpleMode.ts';
const none = { media: 0, text: '', offer: false };
test('the shell names the same four', () => assert.deepEqual(makeKinds({}), SIMPLE_CREATE.map(x => x.toLowerCase())));
test('four choices, and Live only where its screen is on', () => { assert.deepEqual(makeKinds({}), ['post', 'story', 'video', 'live']); assert.deepEqual(makeKinds({ Live: false }), ['post', 'story', 'video']); });
test('the gallery opens by itself only on an empty page that came from +', () => {
  assert.equal(opensGallery(startOf('post').params, none), 'all'); assert.equal(opensGallery(startOf('video').params, none), 'videos');
  for (const [p, h] of [[undefined, none], [{ mode: 'story' }, none], [{ pick: 'all', draftId: 'd' }, none], [{ pick: 'all' }, { ...none, media: 1 }], [{ pick: 'all' }, { ...none, text: 'hi' }], [{ pick: 'all' }, { ...none, offer: true }]] as any) assert.equal(opensGallery(p, h), null);
});
test('every advanced tool sits behind More, and who sees it never does', () => {
  const s = readFileSync(new URL('../src/screens/Studio.tsx', import.meta.url), 'utf8');
  for (const x of ["{adv('video') && local?.kind === 'video'", "{adv('canvas') && canvasOn", "{adv('later') && mode !== 'story' && schedOn", "{!adv('about') ? null : mode", "{adv('words') && sugOn", "{adv('looks') ?", "textOk && adv('layers') ? <LayerEditor", "drawOk && adv('draw')"]) assert.ok(s.includes(x), x);
  assert.ok(!/adv[^\n]*who_sees_it/.test(s));
});
test('each tool a section waits for is on one of the lists, so nothing is out of reach', () => {
  const s = readFileSync(new URL('../src/screens/Studio.tsx', import.meta.url), 'utf8'); const used = new Set([...s.matchAll(/adv\('(\w+)'\)/g)].map(m => m[1]));
  for (const k of used) assert.ok(s.includes(`['${k}', $t(`) || s.includes(`['${k}', '`) || s.includes(`['${k}', mode`) || s.includes(`x === '${k}'`), k);
});
test('simple: no mood unless picked', () => assert.match(readFileSync(new URL('../src/screens/Studio.tsx', import.meta.url), 'utf8'), /simpleMood && !moodPicked \? ''/));
