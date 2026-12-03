import { test } from 'node:test'; import assert from 'node:assert/strict';
import { inTrim, momentOf, momentTrim, seconds } from '../src/lib/moment';
import { parseIncoming } from '../src/lib/incoming';
import { focusHides } from '../src/lib/focusRules';
test('a moment never shows what the author cut', () => {
  const edit = { trimStart: 5, trimEnd: 20 };
  assert.deepEqual(momentTrim(edit, '8', '12'), { trimStart: 8, trimEnd: 12 });
  assert.deepEqual(momentTrim(edit, 8, 99), { trimStart: 8, trimEnd: 20 });
  assert.deepEqual(momentTrim(edit, 2, 12), { trimStart: 5, trimEnd: 12 });
  assert.equal(momentTrim(edit, 20), null); assert.equal(momentTrim(edit, 2, 4), null); assert.equal(momentTrim(edit, 2), null);
  assert.deepEqual(momentTrim(null, 8), { trimStart: 8, trimEnd: 0 });
  for (const bad of [undefined, null, '', 'x', -1, NaN, Infinity]) assert.equal(momentTrim(edit, bad), null);
  assert.equal(inTrim(edit, 4), false); assert.equal(inTrim(edit, 21), false); assert.equal(inTrim(edit, 10), true); assert.equal(inTrim(null, 900), true);
});
test('times people write', () => {
  assert.equal(seconds('75'), 75); assert.equal(seconds('1:15'), 75); assert.equal(seconds(' 0:05.5 '), 5.5);
  for (const bad of ['', 'a', '1:75', '-3', '1:2:3']) assert.equal(seconds(bad), null);
});
test('a shared moment keeps its time, and nothing else from the link', () => {
  assert.deepEqual(parseIncoming('https://s.example/p/1?t=12.5&end=20&token=x'), { kind: 'resolve', url: 'https://s.example/p/1', moment: { t: '12.5', end: '20' } });
  assert.deepEqual(parseIncoming('vibeloop://p/1?t=3'), { kind: 'resolve', url: 'vibeloop://p/1', moment: { t: '3' } });
  assert.equal(momentOf('https://s.example/p/1?t=1;drop'), null); assert.equal(momentOf('https://s.example/@a?t=1'), null);
});
test('Focus Viewing hides only listed panels, with both switches on', () => {
  const f = { focusViewing: true };
  assert.equal(focusHides(f, true, ['counts'], 'counts'), true); assert.equal(focusHides(f, true, ['counts'], 'sponsored'), false);
  assert.equal(focusHides(f, false, ['counts'], 'counts'), false); assert.equal(focusHides({}, true, ['counts'], 'counts'), false); assert.equal(focusHides(f, true, null, 'counts'), false);
});
