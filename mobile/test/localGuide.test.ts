import test from 'node:test'; import assert from 'node:assert/strict';
import { bySeason, clock, gateNow, indiaMinutes, monthLine, priceLine } from '../src/lib/localGuide.ts';
test('a gate: open or shut, over midnight, at the edges', () => {
  assert.deepEqual(gateNow('06:00', '21:00', 20 * 60 + 30), { open: true, left: 30 }); assert.deepEqual(gateNow('06:00', '21:00', 21 * 60), { open: false, left: 540 }); assert.deepEqual(gateNow('06:00', '21:00', 300), { open: false, left: 60 }); assert.deepEqual(gateNow('06:00', '21:00', 360), { open: true, left: 900 });
  assert.deepEqual(gateNow('18:00', '02:00', 60), { open: true, left: 60 }); assert.equal(gateNow('18:00', '02:00', 600)!.open, false); assert.equal(gateNow('x', '02:00', 1), null); assert.equal(indiaMinutes(new Date('2026-12-14T20:00:00Z')), 90); });
test('prices, hours and months are said plainly', () => {
  assert.equal(priceLine({ low: null, high: null, unit: 'each' }), ''); assert.equal(priceLine({ low: 0, high: null, unit: '' }), 'Free'); assert.equal(priceLine({ low: 20, high: 40, unit: 'one way' }), '₹20 to ₹40 one way'); assert.equal(priceLine({ low: 30, high: 30, unit: '' }), '₹30');
  assert.equal(clock('00:05'), '12:05 am'); assert.equal(clock('12:00'), '12 pm'); assert.equal(clock('21:00'), '9 pm'); assert.equal(monthLine([6, 7]), 'Jun, Jul'); assert.equal(monthLine([]), '');
  const f = (id: string, months: number[]) => ({ id, months }) as any; assert.deepEqual(bySeason([f('a', [6]), f('b', []), f('c', [12])], 12).map(x => x.id), ['b', 'c', 'a']); });
