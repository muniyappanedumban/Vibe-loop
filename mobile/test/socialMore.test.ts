// The rules of the six features in screens/SocialMore.tsx, and that each stays behind its own switch.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { calmLeft, fitSlots, isPhotoSticker, picsFor, slotsOf } from '../src/lib/socialMore';
const at = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');
test('quiet time: never zero left, and over is over', () => {
  assert.deepEqual(calmLeft(1000 + 60_000, 1000), { days: 0, hours: 1 }); assert.deepEqual(calmLeft(1000 + 168 * 3_600_000, 1000), { days: 7, hours: 0 }); assert.equal(calmLeft(1000, 1000), null); assert.equal(calmLeft(null, 1), null);
});
test('poll pictures follow their choices; none at all sends nothing', () => {
  assert.deepEqual(picsFor(['A', 'B'], { B: '/media/b.jpg', gone: '/media/x.jpg' }), [null, '/media/b.jpg']); assert.equal(picsFor(['A', 'B'], { gone: '/media/x.jpg' }), undefined);
});
test('cuts: clips take the length of their shot, a short clip stays whole', () => {
  assert.deepEqual(slotsOf([1.5, 'x', 0, 999, 2]), [1.5, 2]); assert.deepEqual(slotsOf(null), []); assert.equal(slotsOf(Array(20).fill(1)).length, 10);
  const c = (dur: number, start = '0') => ({ dur, start, end: String(dur) }); assert.deepEqual(fitSlots([c(10), c(1), c(8, '2'), c(9)], [2.5, 3, 1.5]).map(x => x.end), ['2.5', '1', '3.5', '9']);
});
test('a photo sticker is the one our server named so', () => { assert.equal(isPhotoSticker({ name: 'sticker.png', mime: 'image/png' }), true); assert.equal(isPhotoSticker({ name: 'sticker.png', mime: 'image/jpeg' }), false); assert.equal(isPhotoSticker(null), false); });
test('each is behind its own switch', () => {
  const s = at('../src/screens/SocialMore.tsx'); for (const k of ['duoFeed', 'calmTime', 'codePosts', 'photoSticker', 'chatPollPics']) assert.ok(s.includes(`useSwitch('${k}')`), k);
  assert.ok(at('../src/screens/Social.tsx').includes("codeOn && !p.collab")); assert.ok(at('../src/chat/screens/Chats.tsx').includes('pollPicsOn && picsFor'));
});
