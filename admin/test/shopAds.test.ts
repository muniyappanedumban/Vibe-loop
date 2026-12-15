import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { festProblem, festWhere, circleProblem, withWho, SWITCHES, bpsOf, percentOf, priceWords, slotMinutes, slotsProblem, type Slot } from '../src/shopAds.ts';

const slot = (p: Partial<Slot> = {}): Slot => ({ id: 'evening', name: 'Evening', from: '17:00', to: '21:00', on: true, bps: 12000, ...p });
test('eighteen switches, each with a plain line that is also in the server list', () => {
  assert.equal(SWITCHES.length, 18); assert.equal(new Set(SWITCHES.map(s => s[0])).size, 18);
  const lines = JSON.parse(fs.readFileSync(new URL('../../backend/app/data/switch_lines.json', import.meta.url), 'utf8'));
  for (const [k, , line] of SWITCHES) { assert.equal(lines[k]?.line, line, k); assert.ok(!/\b(flag|endpoint|bps|cpm)\b/i.test(line), k); }
});
test('a price is typed as a percentage of the normal price', () => {
  assert.equal(bpsOf('120'), 12000); assert.equal(bpsOf('80.5'), 8050); assert.equal(bpsOf(''), null); assert.equal(bpsOf('5'), null); assert.equal(bpsOf('abc'), null);
  assert.equal(percentOf(12000), '120'); assert.equal(priceWords(12000), '+20 %'); assert.equal(priceWords(8000), '-20 %'); assert.equal(priceWords(10000), 'normal price');
});
test('a slot past midnight belongs to the day it starts', () => {
  assert.equal(slotMinutes({ from: '22:00', to: '02:00' }), 240); assert.equal(slotMinutes({ from: '17:00', to: '20:30' }), 210);
});
test('the list is checked before it is sent', () => {
  assert.equal(slotsProblem([slot(), slot({ id: 'night', name: 'Night', from: '21:00', to: '06:00', bps: 8000 })], 30), null);
  assert.match(slotsProblem([slot(), slot()], 30)!, /same short name/);
  assert.match(slotsProblem([slot({ from: '17:00', to: '17:10' })], 30)!, /shortest run/);
  assert.match(slotsProblem([slot({ id: 'Evening Time' })], 30)!, /short name/);
  assert.match(slotsProblem([slot({ bps: 500 })], 30)!, /10 to 1000 %/);
  assert.match(slotsProblem([slot({ dayBps: { funday: 12000 } })], 30)!, /funday/);
  assert.match(slotsProblem(Array.from({ length: 13 }, (_, i) => slot({ id: `s${i}x` })), 30)!, /At most 12/);
});
test('staff must write a note to pause or stop an ad, and the note is sent', () => {
  const desk = fs.readFileSync(new URL('../src/pages/AdsDesk.tsx', import.meta.url), 'utf8');
  for (const a of ['pause', 'cancel']) assert.match(desk, new RegExp(`needNote\\(c\\.id\\)[^\\n]*action: '${a}', note: note\\[c\\.id\\]`), a);
});

test('another price on some days is typed as "sat 150, sun 150"', async () => {
  const { daysOf, daysText } = await import('../src/shopAds.ts');
  assert.deepEqual(daysOf('sat 150, SUN 120.5'), { sat: 15000, sun: 12050 }); assert.deepEqual(daysOf(''), {}); assert.deepEqual(daysOf(' , '), {});
  for (const bad of ['sat', 'sat 5', 'sat 1001', 'xyz 150', 'sat 150, sat 120', 'saturday 150', 'sat abc']) assert.equal(daysOf(bad), null, bad);
  assert.equal(daysText({ sun: 12050, sat: 15000 }), 'sat 150, sun 120.5'); assert.equal(daysText(undefined), '');
});

test('the circle has two sizes in order, and no tick means every business', () => {
  assert.equal(circleProblem('1', '100'), null); assert.match(circleProblem('0.2', '5')!, /0\.5/); assert.match(circleProblem('9', '5')!, /bigger/); assert.match(circleProblem('', '5')!, /numbers/); assert.match(circleProblem('1', '900')!, /500/);
  const a = withWho({}, 'event', 'verified'); assert.deepEqual(a, { event: ['verified'] }); assert.deepEqual(withWho(a, 'event', 'verified'), {});
});
test('a festival date needs a real coming date, a name and where it was checked', () => {
  const f = { date: '2027-01-15', name: 'Pongal', source: 'State holiday order' }; assert.equal(festProblem(f, '2026-12-16'), null);
  assert.match(festProblem({ ...f, date: '2026-12-01' }, '2026-12-16')!, /from today/); assert.match(festProblem({ ...f, name: ' ' }, '2026-12-16')!, /name/); assert.match(festProblem({ ...f, source: '' }, '2026-12-16')!, /where/i);
  assert.equal(festWhere([], x => x), 'All of India'); assert.equal(festWhere(['TN'], () => 'Tamil Nadu'), 'Tamil Nadu');
});
