import { test } from 'node:test'; import assert from 'node:assert/strict';
import { adPages, pageAfter } from '../src/lib/adPages.ts';
import { lookProblem } from '../src/lib/adLevels.ts';
const ad = (n: number, format = 'blink') => ({ creative: { format, media: Array.from({ length: n }, (_, i) => ({ url: `/media/${i}.jpg`, kind: i ? 'image' : 'video', durationSec: i ? null : 8 })) } });
test('pages only for a story with more than one, and only while the switch is on', () => {
  assert.equal(adPages(ad(3), false), null); assert.equal(adPages(ad(1), true), null); assert.equal(adPages(ad(3, 'carousel'), true), null); assert.equal(adPages(null, true), null);
  assert.deepEqual(adPages(ad(3), true)!.map(p => [p.video, p.ms]), [[true, 12000], [false, 5000], [false, 5000]]); assert.equal(adPages(ad(9), true)!.length, 5);
});
test('a tap goes on or back, never before the first', () => { assert.equal(pageAfter(0, 3, true), 0); assert.equal(pageAfter(1, 3, false), 2); assert.equal(pageAfter(2, 3, false), null); });
test('the writer may add as many as the admin allows', () => {
  assert.equal(lookProblem('blink', ['image', 'video'], ['blinks'], 'A', '', 3), null); assert.match(lookProblem('blink', ['image', 'video'], ['blinks'], 'A', '')!, /one photo or video/); assert.match(lookProblem('blink', [], ['blinks'], 'A', '', 3)!, /1 to 3/);
});
