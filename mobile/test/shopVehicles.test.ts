import { test } from 'node:test';
import assert from 'node:assert/strict';
import { bodyOf, EMPTY, formOf, kindLine, missing, nextForm, paperLack, rentalsUrl, rentLine, type Mine } from '../src/lib/shopVehicles';

const en = (_k: string, s: string) => s;
const full = { ...EMPTY, name: 'Honda Activa 6G', day: '500', licence: 'TN/RENT/014', area: 'Anna Nagar', lat: 13.08, lng: 80.2 };
test('the form says the one thing still missing, then is ready', () => {
  assert.equal(missing(EMPTY), 'name'); assert.equal(missing({ ...full, seats: '0' }), 'seats'); assert.equal(missing({ ...full, day: '0' }), 'day'); assert.equal(missing({ ...full, hour: 'abc' }), 'hour');
  assert.equal(missing({ ...full, deposit: 'x' }), 'deposit'); assert.equal(missing({ ...full, licence: '1' }), 'licence'); assert.equal(missing({ ...full, area: ' ' }), 'area'); assert.equal(missing({ ...full, lat: null }), 'place');
  assert.equal(missing(full), null);
});
test('what is sent, and the same vehicle back in the form', () => {
  const b = bodyOf({ ...full, deposit: '2,000' }); assert.equal(b.dayPaise, 50000); assert.equal(b.hourPaise, null); assert.equal(b.depositPaise, 200000);
  const v: Mine = { ...b, id: 'veh1', paused: false, state: 'ok', reason: '', lacking: [] }; assert.deepEqual(bodyOf(formOf(v)), b);
  assert.equal(nextForm([v]).licence, 'TN/RENT/014'); assert.equal(nextForm([v]).name, ''); assert.deepEqual(nextForm([]), EMPTY);
  assert.equal(rentLine(v, en), '₹500 a day · deposit ₹2,000'); assert.equal(kindLine(v, en), 'Two wheeler · Petrol · 2 seats');
});
test('the search sends a rounded place and only the chosen filters', () => {
  assert.equal(rentalsUrl({ lat: 13.08271, lng: 80.27072 }, {}), '/travel/rentals?lat=13.083&lng=80.271&km=50');
  assert.equal(rentalsUrl({ lat: 13, lng: 80 }, { wheels: 4, fuel: 'electric' }), '/travel/rentals?lat=13.000&lng=80.000&km=50&wheels=4&fuel=electric');
});
test('papers: each one asked for, with a last day that is still to come; none of pollution for an electric one', () => {
  const now = Date.parse('2026-12-17T10:00:00+05:30'), ok = { number: 'TN01AB1234', until: '31-12-2027' };
  assert.equal(paperLack({ fuel: 'petrol', papers: {} }, ['rc', 'puc'], now), 'rc'); assert.equal(paperLack({ fuel: 'petrol', papers: { rc: ok } }, ['rc', 'puc'], now), 'puc'); assert.equal(paperLack({ fuel: 'electric', papers: { rc: ok } }, ['rc', 'puc'], now), null);
  assert.equal(paperLack({ fuel: 'petrol', papers: { rc: { ...ok, until: '16-12-2026' } } }, ['rc'], now), 'rc'); assert.equal(paperLack({ fuel: 'petrol', papers: { rc: { ...ok, until: 'soon' } } }, ['rc'], now), 'rc');
  assert.deepEqual(bodyOf({ ...full, papers: { rc: ok, puc: { number: '', until: '' } } }).papers, { rc: { number: 'TN01AB1234', until: '2027-12-31' } });
});
