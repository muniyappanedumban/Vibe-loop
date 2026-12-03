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
  assert.equal(walletLine({ id: 'a', kind: 'debit', amount: 150, reason: 'Creator Pro', at: Date.UTC(2026, 11, 3) }).title, 'Used −150 wallet credits');
  assert.match(walletLine({ id: 'b', kind: 'credit', amount: 500, reason: 'Promo', at: Date.UTC(2026, 11, 3), expiresAt: Date.UTC(2027, 2, 3) }).sub, /^Promo · 3 Dec 2026 · expires 3 Mar 2027$/);
});
test('the wallet screen says "not cash" and offers no withdraw or transfer, and both screens are strictly gated', () => {
  const s = readFileSync(new URL('../src/screens/MyAccess.tsx', import.meta.url), 'utf8');
  assert.ok(s.includes('NOT_CASH')); assert.doesNotMatch(s, /withdraw|transfer|cash ?out/i);
  assert.match(s, /features\.access_v2 === true/); assert.match(s, /features\.wallet === true/); assert.doesNotMatch(s, /useFeature\(/);
  assert.ok(NOT_CASH.includes('not cash'));
});
test('no billing period: the price is shown without one, never "/ null"', () => { assert.match(accessLine({ ...base, layer: 4, why: 'not_entitled', price: { code: 'x', amount: 19900, currency: 'INR', period: null } }).words, /^₹199 incl\. GST\./); });
import { askLine, canAsk, notReady, type AccessAsk } from '../src/lib/myAccess.ts';
import { countWords, isBill, lineWords, taxWords } from '../src/lib/billPreview.ts';
const ask = (o: Partial<AccessAsk>): AccessAsk => ({ id: '1', feature: 'studio_video', mode: 'glow', status: 'pending', sentAt: 1, ...o }); const no = { ...base, layer: 4 as const, why: 'not_entitled' as const };
test('asking: only where a person could say yes; never a legal block, a switched-off feature or something for sale', () => { assert.equal(canAsk(no, []), true); for (const layer of [1, 2, 5] as const) assert.equal(canAsk({ ...no, layer }, []), false); assert.equal(canAsk({ ...no, price: { code: 'x', amount: 100, currency: 'INR', period: null } }, []), false); });
test('asking again: not while waiting, not after a final no; the newest answer counts, for both sides together', () => {
  assert.equal(canAsk(no, [ask({})]), false); assert.equal(canAsk(no, [ask({ mode: 'both' })]), false);
  assert.equal(canAsk(no, [ask({ status: 'rejected' })]), false); assert.equal(canAsk(no, [ask({ status: 'rejected', canResubmit: true })]), true); assert.equal(canAsk(no, [ask({ status: 'withdrawn', sentAt: 1 }), ask({ sentAt: 2 })]), false);
  assert.match(askLine(ask({ status: 'rejected', reason: 'Too new', sentAt: Date.UTC(2026, 11, 3) })), /^Not approved · Too new · 3 Dec 2026$/);
});
test('campaign cost: an odd answer is not a cost; while the preview is on nothing is sent without one', () => {
  const b = { type: 'fixed', days: 14, lines: [{ code: 'a', label: 'Fee', amount: 150000, unit: 'campaign' }], taxPct: 18, tax: 27000, totalMax: 177000, paymentNeeded: 177000, refundTerms: null, taxIncluded: true };
  assert.equal(isBill(b), true); assert.equal(lineWords(b.lines[0]), 'Fee: ₹1,500'); for (const x of [null, {}, { ...b, totalMax: -1 }, { ...b, totalMax: 1.5 }, { ...b, lines: [{ label: 'x' }] }]) assert.equal(isBill(x), false);
  const s = readFileSync(new URL('../src/screens/Business.tsx', import.meta.url), 'utf8'); assert.match(s, /disabled=\{busy \|\| !bill\.ready\} onPress=\{\(\) => act\('submit'\)\}/); assert.match(readFileSync(new URL('../src/components/BillPreview.tsx', import.meta.url), 'utf8'), /billPreview === true/);
});
test('a request that came too early says what comes first', () => {
  assert.equal(notReady({ detail: { code: 'not_ready', missing: ['mobile', 'document:shop_licence'] } }), 'First: confirm your mobile number; have this document accepted: shop licence.'); assert.equal(notReady({ detail: 'Already waiting' }), null); assert.equal(notReady(undefined), null); assert.equal(notReady({ detail: { code: 'not_ready', missing: ['adult', 'mobile'] } }), 'This is only for people 18 or older.');
});
test('campaign cost words: GST inside the price, and what an app campaign is billed on', () => {
  const b: any = { type: 'cpi', days: 1, lines: [], taxPct: 18, tax: 27000, totalMax: 177000, paymentNeeded: 0, refundTerms: null, taxIncluded: true };
  assert.equal(isBill(b), true); assert.equal(taxWords(b), 'Includes ₹270 GST (18%)'); assert.equal(taxWords({ ...b, tax: 0 }), ''); assert.match(countWords({ clicks: 9, downloads: 4, verifiedInstalls: 2, billedOn: 'verifiedInstalls' }), /2 verified installs\. You pay for verified installs\.$/);
  assert.equal(countWords({ clicks: null, downloads: 0, verifiedInstalls: 60, billedOn: 'verifiedInstalls' }), 'So far: clicks hidden, 0 downloads, 60 verified installs. You pay for verified installs.');
  assert.equal(countWords({ clicks: null, downloads: null, verifiedInstalls: null, billedOn: null }), '');
});
