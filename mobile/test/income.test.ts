import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { final, move, objection, ORDER, sorted, sourceName, steps, today, viewsFit, viewsTyped } from '../src/lib/income';
const t = (_: string, d: string) => d; const none = { estimated: 0, held: 0, waiting: 0, approved: 0, available: 0, paid: 0 };
test('fourteen sources, each with its own name and once in the list', () => {
  assert.equal(ORDER.length, 14); assert.equal(new Set(ORDER.map(key => sourceName({ key }, t))).size, 14); for (const key of ORDER) assert.notEqual(sourceName({ key }, t), key);
  assert.deepEqual(sorted([{ ...none, key: 'new' }, { ...none, key: 'tips' }, { ...none, key: 'views' }, { ...none, key: 'tips' }]).map(x => x.key), ['views', 'tips', 'new']); });
test('only steps with money are shown, estimated first and apart', () => {
  assert.deepEqual(steps({ ...none, estimated: 5, paid: 7 }, t).map(x => x.key), ['estimated', 'paid']); assert.deepEqual(steps(none, t), []); assert.equal(final({ estimated: 1000, held: 100, waiting: 1, approved: 2, available: 3, paid: 4 }), 10); });
test('days are Indian days; a month step from the 31st stays inside the month', () => {
  assert.equal(today(Date.parse('2026-12-16T18:29:00Z')), '2026-12-16'); assert.equal(today(Date.parse('2026-12-16T18:30:00Z')), '2026-12-17');
  assert.equal(move('2027-01-31', 'month', 1), '2027-02-28'); assert.equal(move('2028-02-29', 'year', -1), '2027-02-28'); assert.equal(move('2027-01-01', 'day', -1), '2026-12-31'); assert.equal(move('2026-12-28', 'week', 1), '2027-01-04'); });
test('views add up or the page says some are still checked', () => {
  assert.ok(viewsFit({ all: 10, counted: 7, leftOut: [{ why: 'own', words: 'Your own', count: 3 }] })); assert.ok(!viewsFit({ all: 10, counted: 7, leftOut: [] })); assert.equal(viewsTyped('1,00,000'), 100000); assert.equal(viewsTyped('0'), null); assert.equal(viewsTyped('12.5'), null); });
test('an objection carries the reference into an ordinary help ticket', () => {
  const o = objection({ title: 'x'.repeat(200), ref: 'INC-1' }, t); assert.equal(o.subject.length, 120); assert.match(o.details, /INC-1/); assert.equal(o.category, 'payment'); });
test('the page: gone while off, an estimate is no promise and never in the total', () => {
  const s = readFileSync(new URL('../src/components/IncomeSources.tsx', import.meta.url), 'utf8'), e = readFileSync(new URL('../src/screens/Earn.tsx', import.meta.url), 'utf8');
  assert.match(s, /incomePage === true/); assert.match(s, /an estimate, not a promise/); assert.doesNotMatch(s, /final\(d\.total\) \+/); assert.match(e, /income \? <IncomeSources/); });
