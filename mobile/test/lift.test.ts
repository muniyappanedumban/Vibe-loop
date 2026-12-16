import test from 'node:test';
import assert from 'node:assert/strict';
import { HALF, days, firstTime, freeWord, isOver, newKey, onDay, sameDay, seatsWord, serviceName, sorted, starsLine, stateWord, stepOf, together, vehicleLine, wayLine, type Going, type State } from '../src/lib/lift';
const t = (_: string, en: string) => en;
test('every state has words and only a booked one has a step', () => {
  const all: State[] = ['asking', 'paying', 'booked', 'here', 'riding', 'done', 'cancelled', 'ended', 'not_there'];
  for (const s of all) assert.notEqual(stateWord({ state: s, service: 'car' }, t), 'Not known yet', s);
  assert.deepEqual(all.map(stepOf), [null, null, 1, 2, 3, 4, null, null, null]); assert.deepEqual(all.filter(isOver), ['done', 'cancelled', 'ended', 'not_there']);
  assert.equal(stateWord({ state: 'done', service: 'parcel' }, t), 'Given'); assert.equal(stateWord({ state: 'new' as State, service: 'car' }, t), 'Not known yet');
});
test('no title is the word "Lift" alone: the word list would show "Boost this"', () => { for (const s of ['bike', 'auto', 'car', 'way', 'parcel'] as const) assert.notEqual(serviceName(s, t), 'Lift'); });
test('money is only added when both parts are known', () => { assert.equal(together(14000, 500), 14500); assert.equal(together(14000, 0), 14000); assert.equal(together(14000, null), null); assert.equal(together(null, 500), null); });
test('the way says about when the road is not known', () => { assert.equal(wayLine(64, 80, false, t), '64 km, 1 h 20 min'); assert.equal(wayLine(4, 9, true, t), 'About 4 km, 9 min'); });
test('stars and vehicle', () => { assert.equal(starsLine({ stars: null, of: 0 }, t), 'No stars yet'); assert.equal(starsLine({ stars: 4.9, of: 212 }, t), '4.9 stars from 212'); assert.equal(vehicleLine({ kind: 'car', name: 'Swift', colour: 'White', seats: 3 }), 'White Swift'); assert.equal(vehicleLine(null), ''); });
test('sorting keeps the list it was given', () => {
  const p = [{ tripId: 'a', leaveAt: 3, price: 100, stars: null }, { tripId: 'b', leaveAt: 1, price: 200, stars: 4 }, { tripId: 'c', leaveAt: 2, price: 100, stars: 5 }] as Going[]; const ids = (x: Going[]) => x.map(i => i.tripId).join('');
  assert.equal(ids(sorted(p, 'soon')), 'bca'); assert.equal(ids(sorted(p, 'cheap')), 'cab'); assert.equal(ids(sorted(p, 'stars')), 'cba'); assert.equal(ids(p), 'abc');
});
test('planning: at least an hour ahead, another day keeps the time', () => {
  const now = new Date(2026, 11, 16, 16, 40).getTime(); const a = firstTime(now); assert.ok(a - now >= 2 * HALF && a - now < 3 * HALF && a % HALF === 0);
  const seven = new Date(2026, 11, 18, 7, 0).getTime(); assert.equal(new Date(onDay(seven, days(now)[3], now)).getHours(), 7); assert.ok(sameDay(onDay(seven, days(now)[3], now), days(now)[3])); assert.equal(onDay(seven, now, now), a); assert.equal(days(now).length, 7);
});
test('a key is new each time and short enough', () => { const k = newKey(); assert.ok(k.length >= 8 && k.length <= 40); assert.notEqual(k, newKey()); });
test('one seat, two seats', () => { assert.equal(seatsWord(1, t), '1 seat'); assert.equal(seatsWord(2, t), '2 seats'); assert.equal(freeWord(1, t), '1 seat free'); });
