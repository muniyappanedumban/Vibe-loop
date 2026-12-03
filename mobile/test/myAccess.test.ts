import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { accessLine, isAccessItem, isWallet, walletLine, showsPref, NOT_CASH } from '../src/lib/myAccess.ts';
const base = { feature: 'studio_video', allowed: false, layer: 2 as const, why: 'switch_off' as const };
test('allowed only when the server says so; a gift shows its end date', () => {
  assert.equal(accessLine({ ...base, allowed: true, layer: 3, why: 'granted', endsAt: Date.UTC(2027, 2, 31) }).state, 'on');
  assert.match(accessLine({ ...base, allowed: true, layer: 3, why: 'granted', endsAt: Date.UTC(2027, 2, 31) }).words, /^Free until 31 Mar 2027/);
});
test('layers 1 to 3 never explain the block or invent a price', () => { for (const l of [1, 2, 3] as const) assert.deepEqual(accessLine({ ...base, layer: l, price: { code: 'x', amount: 1000, currency: 'INR', period: 'month' } }), { state: 'off', words: 'Not available on your account' }); });
test('layer 4 shows the price and promises terms before paying; no price = not offered', () => {
  assert.match(accessLine({ ...base, layer: 4, why: 'not_entitled', price: { code: 'x', amount: 19900, currency: 'INR', period: 'month' } }).words, /^₹199 \/ month incl\. GST\. You see the full price and terms before paying\.$/);
  assert.equal(accessLine({ ...base, layer: 4, why: 'not_entitled' }).state, 'off');
});
test('layer 5 is the person\'s own choice; their switch never shows on a block', () => { assert.equal(accessLine({ ...base, layer: 5, why: 'pref_off' }).state, 'mine'); assert.equal(showsPref({ ...base, layer: 5, why: 'pref_off' }), true); assert.equal(showsPref({ ...base, layer: 3, why: 'denied' }), false); });
test('shapes are checked; a negative or fractional balance is refused', () => {
  assert.equal(isAccessItem({ ...base, layer: 7 }), false); assert.equal(isWallet({ balance: -1, available: 0, expired: 0, history: [] }), false); assert.equal(isWallet({ balance: 1.5, available: 0, expired: 0, history: [] }), false); assert.equal(isWallet({ balance: 0, available: 0, expired: 0, history: [] }), true);
});
test('wallet lines sign the amount and show the balance after', () => {
  assert.equal(walletLine({ id: 'a', kind: 'debit', amount: 150, reason: 'Creator Pro', at: Date.UTC(2026, 11, 3) }).title, 'Used −150 credits');
  assert.match(walletLine({ id: 'b', kind: 'credit', amount: 500, reason: 'Promo', at: Date.UTC(2026, 11, 3), expiresAt: Date.UTC(2027, 2, 3) }).sub, /^Promo · 3 Dec 2026 · expires 3 Mar 2027$/);
});
test('the wallet screen says "not cash" and offers no withdraw or transfer, and both screens are strictly gated', () => {
  const s = readFileSync(new URL('../src/screens/MyAccess.tsx', import.meta.url), 'utf8');
  assert.ok(s.includes('NOT_CASH')); assert.doesNotMatch(s, /withdraw|transfer|cash ?out/i);
  assert.match(s, /features\.access_v2 === true/); assert.match(s, /features\.wallet === true/); assert.doesNotMatch(s, /useFeature\(/);
  assert.ok(NOT_CASH.includes('not cash'));
});
test('no billing period: the price is shown without one, never "/ null"', () => { assert.match(accessLine({ ...base, layer: 4, why: 'not_entitled', price: { code: 'x', amount: 19900, currency: 'INR', period: null } }).words, /^₹199 incl\. GST\./); });
