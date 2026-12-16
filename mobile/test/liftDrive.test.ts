import test from 'node:test'; import assert from 'node:assert/strict';
import { awayKm, best, codeFor, filters, left, matches, photoFor, pickAt, plateOk, priceStep, rupeesToPaise, stays, stepPrice, type Asked } from '../src/lift/drive';
const a = (id: string, o: Partial<Asked> = {}): Asked => ({ id, answer: 'rang', service: 'bike', from: 'A', to: 'B', fromAt: { lat: 12, lng: 78 }, toAt: null, km: 10, far: false, seats: 1, laterAt: null, until: 1000, offer: null, price: null, suggest: 5000, least: 3000, most: 9000, parcel: null, women: false, person: { name: 'Riya' }, tripId: null, ...o });
test('best first: my own way, then what a driven kilometre brings, the empty way counted', () => {
  const me = { lat: 12, lng: 78 }, far = { lat: 12.2, lng: 78 };
  assert.deepEqual(best([a('far', { fromAt: far, suggest: 6000 }), a('near'), a('own', { tripId: 't', suggest: 2000 }), a('over', { until: 5 }), a('said', { answer: 'yes' })], me, 10).map(x => x.id), ['own', 'near', 'far']);
  assert.equal(awayKm(null, me), null); assert.ok(Math.abs(awayKm(me, far)! - 29.6) < 0.5);
});
test('a filter is shown only when it changes the list', () => {
  assert.deepEqual(filters([a('1'), a('2')]), []); const l = [a('1'), a('2', { service: 'parcel', far: true })]; assert.deepEqual(filters(l), ['all', 'town', 'far', 'bike', 'parcel']); assert.deepEqual(l.filter(x => matches(x, 'far')).map(x => x.id), ['2']);
});
test('the price stays between the smallest and the biggest', () => { assert.equal(stepPrice(8800, 500, 3000, 9000), 9000); assert.equal(stepPrice(3100, -500, 3000, 9000), 3000); assert.equal(priceStep(5000), 500); assert.equal(priceStep(30000), 1000); });
test('codes, photos and what stays', () => {
  assert.equal(codeFor({ state: 'here', service: 'bike' }), 'start'); assert.equal(codeFor({ state: 'riding', service: 'bike' }), null); assert.equal(codeFor({ state: 'riding', service: 'parcel' }), 'end'); assert.equal(codeFor({ state: 'here', service: 'bike', needs: { start: false, end: true } }), null); assert.equal(codeFor({ state: 'riding', service: 'bike', needs: { start: false, end: true } }), 'end'); assert.equal(photoFor({ state: 'booked', service: 'parcel' }), false); assert.ok(photoFor({ state: 'here', service: 'parcel' }));
  assert.equal(stays(14000, 400), 13600); assert.equal(stays(14000, null), null); assert.equal(left(65_000, 0), '1:05'); assert.equal(left(0, 5), '0:00'); assert.equal(pickAt(0, 60), 12); assert.equal(pickAt(90, 10), 60);
});
test('number plates and prices as typed', () => { assert.ok(plateOk('tn 30 ab-1234') && plateOk('22 BH 1234 AA')); assert.ok(!plateOk('hello')); assert.equal(rupeesToPaise('4.5'), 450); assert.equal(rupeesToPaise('x'), null); });
