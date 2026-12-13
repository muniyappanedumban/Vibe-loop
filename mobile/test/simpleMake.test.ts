import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { makeKinds, opensGallery, simpleOn, startOf } from '../src/lib/simpleMake';
const none = { media: 0, text: '', offer: false };
test('off unless the admin switched it on', () => { for (const f of [undefined, {}, { simpleMode: false }, { simpleMode: 1 }]) assert.equal(simpleOn(f as any), false); assert.equal(simpleOn({ simpleMode: true }), true); });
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
