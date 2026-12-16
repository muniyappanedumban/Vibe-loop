import { test } from 'node:test'; import assert from 'node:assert/strict';
import { aloud, type Parts } from '../src/lib/readAloudRules.ts';
const t = (_: string, en: string) => en, money = (n: number) => `₹${n / 100}`; const none: Parts = { what: 'other', service: null, seats: null, from: null, to: null, km: null, amount: null, offer: false, at: null, items: null };
test('an order as it is said aloud', () => {
  assert.equal(aloud({ ...none, what: 'lift', service: 'bike', seats: 1, from: 'Salem', to: 'Erode', km: 64, amount: 14000 }, t, money), 'New lift. 1 person. From Salem to Erode. 64 kilometres. ₹140.');
  assert.equal(aloud({ ...none, what: 'lift', service: 'parcel', seats: 1, from: 'Salem', to: 'Erode', km: 64, amount: 7000, offer: true }, t, money), 'New parcel. From Salem to Erode. 64 kilometres. They offer ₹70.');
  assert.equal(aloud({ ...none, what: 'order', items: 3, amount: 31000 }, t, money), 'New order. 3 things. ₹310.');
  assert.equal(aloud({ ...none, what: 'job', from: 'Anbu Stores' }, t, money), 'New delivery.'); assert.equal(aloud(none, t, money), 'New order.');
});
