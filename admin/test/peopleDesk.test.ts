import { test } from 'node:test'; import assert from 'node:assert/strict';
import { rangeOf, indiaDay, count } from '../src/peopleDesk.ts';
test('ranges are India days and include both ends', () => {
  assert.equal(indiaDay(Date.parse('2026-12-14T19:00:00Z')), '2026-12-15');
  assert.deepEqual(rangeOf('week', '2026-12-14'), { first: '2026-12-08', last: '2026-12-14' });
  assert.deepEqual(rangeOf('month', '2026-03-01'), { first: '2026-01-31', last: '2026-03-01' });
  assert.deepEqual(rangeOf('yesterday', '2026-01-01'), { first: '2025-12-31', last: '2025-12-31' });
});
test('typed dates the server would refuse are not sent', () => {
  for (const [a, b] of [['', ''], ['2026-12-10', '2026-12-01'], ['2026-12-01', '2026-12-20'], ['2024-01-01', '2026-01-01'], ['2026-13-01', '2026-12-01']]) assert.equal(rangeOf('custom', '2026-12-14', a, b), null);
  assert.deepEqual(rangeOf('custom', '2026-12-14', '2026-12-01', '2026-12-14'), { first: '2026-12-01', last: '2026-12-14' });
});
test('a missing number is never shown as zero', () => { assert.equal(count(null), 'Not counted'); assert.equal(count(0), '0'); assert.equal(count(1234567), '12,34,567'); });
import { paiseOf, profitOf, rupees } from '../src/peopleDesk.ts';
test('rupees typed become paise, and profit is unknown until costs are typed', () => {
  assert.equal(paiseOf('1,250.50'), 125050); assert.equal(paiseOf(''), 0); assert.equal(paiseOf('-5'), null); assert.equal(paiseOf('1.234'), null); assert.equal(paiseOf('abc'), null);
  assert.equal(profitOf(1000, undefined), null); assert.equal(profitOf(1000, {}), null); assert.equal(profitOf(1000, { servers: 300, other: 900 }), -200);
  assert.equal(rupees(125050), '₹1,250.5');
});
