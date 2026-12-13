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
  for (const x of ["{adv && local?.kind === 'video'", '{adv && canvasOn', "{adv && mode !== 'story' && schedOn", '{!adv ? null : mode', '{adv && sugOn']) assert.ok(s.includes(x), x);
  assert.ok(!/adv[^\n]*who_sees_it/.test(s));
});
