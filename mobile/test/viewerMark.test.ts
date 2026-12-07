import test from 'node:test';
import assert from 'node:assert/strict';
import { markRows } from '../src/lib/viewerMark';

test('the mark covers the screen with the name and time; no name, no mark', () => {
  const r = markRows('riya', new Date(2026, 11, 3, 9, 5), 390, 844)!; assert.ok(r.every(x => x.text.includes('riya · 03.12. 09:05')));
  assert.ok(r[0].top <= 0 && r[r.length - 1].top >= 844 - 130 && r.every((x, i) => !i || x.top - r[i - 1].top <= 130));
  for (const n of ['', '  ', null, undefined]) assert.equal(markRows(n, new Date(), 390, 844), null); assert.equal(markRows('a', new Date(), 0, 0), null);
});
