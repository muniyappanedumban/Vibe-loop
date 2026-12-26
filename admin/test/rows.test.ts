/** The small lists staff keep (rows.ts): what is written in a box becomes the value the server asks for, and what stands in the way is said in words. */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { dayOf, list, msOf, ready, rowsProblem, typed, type Col } from '../src/rows.ts';

const HOURS: Col[] = [{ k: 'from', label: 'From hour', kind: 'number', least: 0, most: 23 }, { k: 'pct', label: 'More (%)', kind: 'number', least: 0, most: 100, whole: false }];
const DAYS: Col[] = [{ k: 'name', label: 'Name', least: 2, most: 10 }, { k: 'day', label: 'Day', kind: 'day', need: false }, { k: 'kind', label: 'Kind', kind: 'choice', choices: [['a', 'A'], ['b', 'B']] }, { k: 'on', label: 'On', kind: 'yes' }];

test('a day in India becomes the server’s time and back', () => {
  const ms = msOf('2026-12-26'); assert.equal(new Date(ms).toISOString(), '2026-12-25T18:30:00.000Z'); assert.equal(dayOf(ms), '2026-12-26');
  assert.equal(msOf('2026-12-26', true) - ms, 86_400_000);                       // the end of the same day
  assert.equal(dayOf(ms + 86_399_999), '2026-12-26'); assert.equal(dayOf(0), ''); assert.equal(dayOf(null), ''); assert.equal(msOf(''), 0); assert.equal(msOf('soon'), 0);
});
test('a row is shown as text and sent as the right kind', () => {
  const t = typed({ from: 22, pct: 12.5, other: 1 }, HOURS); assert.deepEqual(t, { from: '22', pct: '12.5' }); assert.deepEqual(ready(t, HOURS), { from: 22, pct: 12.5 });
  assert.deepEqual(ready({ name: ' Pongal ', day: '2027-01-15', kind: 'a', on: true }, DAYS), { name: 'Pongal', day: '2027-01-15', kind: 'a', on: true });
  assert.deepEqual(typed({}, DAYS), { name: '', day: '', kind: '', on: false });
});
test('the first thing to put right is said with its row', () => {
  const ok = { name: 'Pongal', day: '', kind: 'a', on: false }; assert.equal(rowsProblem([ok], DAYS), '');
  assert.match(rowsProblem([ok, { ...ok, name: 'P' }], DAYS), /^Row 2, name: at least 2/); assert.match(rowsProblem([{ ...ok, name: '' }], DAYS), /fill it in/);
  assert.match(rowsProblem([{ ...ok, day: '15 Jan' }], DAYS), /choose a day/); assert.match(rowsProblem([{ ...ok, kind: 'z' }], DAYS), /choose one/);
  assert.match(rowsProblem([{ from: '24', pct: '1' }], HOURS), /at most 23/); assert.match(rowsProblem([{ from: '1.5', pct: '1' }], HOURS), /whole number/); assert.match(rowsProblem([{ from: 'x', pct: '1' }], HOURS), /write a number/);
  assert.equal(rowsProblem([{ from: '0', pct: '0.5' }], HOURS), ''); assert.match(rowsProblem([ok, ok, ok], DAYS, 2), /At most 2 rows/);
});
test('words between commas, each once', () => { assert.deepEqual(list(' a, b\nc,,a '), ['a', 'b', 'c']); assert.deepEqual(list(''), []); });
