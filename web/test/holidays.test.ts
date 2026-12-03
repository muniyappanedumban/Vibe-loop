import { test } from 'node:test'; import assert from 'node:assert/strict';
import { holidaysBetween, holidaysOn, holidayText, type Holiday } from '../src/holidayModel.ts';
const H: Holiday[] = [{ date: '2027-01-26', name: 'Republic Day', kind: 'public' }, { date: '2027-08-15', name: 'Independence Day', kind: 'public' }];
test('off unless the switch is exactly true', () => { for (const f of [null, {}, { holidayDates: 'true' }, { holidayDates: 1 }]) assert.equal(holidaysOn(f as any), false); assert.equal(holidaysOn({ holidayDates: true }), true); });
test('first and last day count; a length in days works without an end', () => {
  assert.equal(holidaysBetween(H, '2027-01-26T23:00', '2027-01-28T10:00').length, 1); assert.equal(holidaysBetween(H, '2027-01-20T10:00', '2027-01-26T00:30').length, 1);
  assert.equal(holidaysBetween(H, '2027-01-20T10:00', undefined, 6).length, 1); assert.equal(holidaysBetween(H, '2027-01-20T00:00', undefined, 6).length, 0); assert.equal(holidaysBetween(H, '2027-01-20T10:00', undefined, 5).length, 0);
  for (const bad of ['', 'x']) assert.deepEqual(holidaysBetween(H, bad), []);
});
test('the sentence names the day, and nothing is said without holidays', () => { assert.equal(holidayText(H.slice(0, 1)), 'Holidays in these dates: Republic Day (26 Jan).'); assert.equal(holidayText([]), ''); assert.match(holidayText([...H, ...H, ...H]), /and 2 more\.$/); });
