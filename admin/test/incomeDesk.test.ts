import { test } from 'node:test';
import assert from 'node:assert/strict';
import { amountWords, dayMs, hundredths, indiaMonth, missing, optional, rupees, whoWords } from '../src/incomeDesk.ts';
test('amounts are read exactly or not at all', () => {
  assert.equal(hundredths('20'), 2000); assert.equal(hundredths('0.5'), 50); assert.equal(hundredths('1.005'), null); assert.equal(hundredths('-1'), null); assert.equal(hundredths(''), null);
  assert.equal(optional(''), null); assert.equal(optional('x'), undefined); assert.equal(optional('0'), undefined);
  assert.equal(rupees(-150), '−₹1.50'); assert.equal(rupees(null), '—'); assert.equal(amountWords('ads', 1250), '12.5% of the ad');
});
test('days and months are those of India', () => {
  assert.equal(dayMs('2026-12-17'), Date.UTC(2026, 11, 16, 18, 30)); assert.equal(dayMs('x'), null);
  assert.equal(indiaMonth(Date.UTC(2026, 11, 31, 19, 0)), '2027-01'); assert.equal(indiaMonth(Date.UTC(2027, 0, 5), 1), '2026-12');
});
test('the desk says what is still missing', () => {
  assert.equal(missing({ dayMax: null, monthMax: null }, [], []).length, 2);
  assert.deepEqual(missing({ dayMax: 1, monthMax: 1 }, [{ source: 'views', state: 'now' }], []), ['Type a budget for views.']);
  assert.deepEqual(missing({ dayMax: 1, monthMax: 1 }, [{ source: 'views', state: 'now' }], [{ name: 'views', source: 'views' }]), []);
});

test('an amount for a state nobody has says so', () => {
  const c = { place: [{ id: 'TN', name: 'Tamil Nadu' }] };
  assert.deepEqual([whoWords('place', 'tn', c), whoWords('place', 'Tamilnad', c), whoWords('campaign', 'diwali', c), whoWords('everyone', '', c)], ['Tamil Nadu', 'Tamilnad (not known, so it counts for nobody)', 'diwali', '']);
});
