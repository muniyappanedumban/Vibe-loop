import { test } from 'node:test';
import assert from 'node:assert/strict';
import { atOf, bodyOf, daysAfter, emptyForm, hoursOf, lackOf, lateToCancel, nightsOf, priceLine, spanOf } from '../src/lib/mobility.ts';

const t = (_k: string, en: string) => en;
const full = { ...emptyForm('stay'), name: 'Hill room', price: '1500', licence: 'TN/HOTEL/1', area: 'Ooty', lat: 11.4, lng: 76.7 };

test('days and hours are India time', () => {
  assert.equal(new Date(atOf('2026-12-20', 0)).toISOString(), '2026-12-19T18:30:00.000Z');
  assert.deepEqual(hoursOf('2026-12-20', atOf('2026-12-20', 21)), [22, 23]);
  assert.deepEqual(daysAfter('2026-12-31', 2, 1), ['2027-01-01', '2027-01-02']);
});
test('a span needs every choice, and an end after the start', () => {
  const c = { day: '2026-12-20', hour: null, until: '2026-12-22', untilHour: null };
  const s = spanOf('stay', c)!; assert.equal(nightsOf(s.from, s.until), 2);
  assert.equal(spanOf('stay', { ...c, until: '2026-12-20' }), null);
  assert.equal(spanOf('vehicle', c), null);
  assert.equal(spanOf('parking', { ...c, hour: 9, until: '2026-12-20', untilHour: 8 }), null);
  assert.ok(spanOf('parking', { ...c, hour: 9, until: '2026-12-20', untilHour: 10 }));
  assert.ok(spanOf('tour', { ...c, until: null }));
});
test('the form says what is missing', () => {
  assert.equal(lackOf(emptyForm('stay')), 'name'); assert.equal(lackOf(full), null);
  assert.equal(lackOf({ ...full, kind: 'tour' }), 'starts'); assert.equal(lackOf({ ...full, offer: '10' }), 'offer'); assert.equal(lackOf({ ...full, lat: null }), 'place');
  const b = bodyOf({ ...full, includes: 'Breakfast\n\n Wi-Fi ' }); assert.equal(b.pricePaise, 150000); assert.deepEqual(b.includes, ['Breakfast', 'Wi-Fi']); assert.equal(b.offerPct, null);
});
test('the offer is in the price, and a late call-off is said', () => {
  assert.match(priceLine({ pricePaise: 100000, unit: 'night', offerPct: 10, offerUntil: '2026-12-31' }, t), /900.*a night/);
  assert.equal(lateToCancel({ state: 'yes', cancelUntil: 5 }, 6), true); assert.equal(lateToCancel({ state: 'asked', cancelUntil: 5 }, 6), false);
});
