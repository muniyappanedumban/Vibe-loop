import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { kindWords, nowWords, pageWords, placeWords, seenBy, toPaise, troubles } from '../src/joinModel';
test('an amount is paise between ₹1 and ₹1,00,000, or nothing', () => { assert.equal(toPaise('20'), 2000); assert.equal(toPaise('19.5'), 1950); for (const s of ['', '0', '0.5', '-3', '1e3', '200000', '1.234']) assert.equal(toPaise(s), null, s); });
test('what a person pays now', () => { const k = { on: true, active: true, price: 2000, rules: 0 }; assert.equal(nowWords(k), '₹20'); assert.match(nowWords({ ...k, on: false }), /switch is off/); assert.match(nowWords({ ...k, active: false }), /no amount yet/); assert.match(nowWords({ ...k, active: false, rules: 1 }), /except/); });
test('nothing chosen = nobody pays', () => { const p = { all: false, states: [], zones: [], districts: [], cities: [], pins: [] }; assert.match(placeWords(p), /nobody pays/); assert.equal(placeWords({ ...p, states: ['TN'] }), 'States: TN'); });
test('the main switch wins over every kind', () => { const k = { on: true, some: false, paused: false }; assert.equal(seenBy(false, k), 'Nobody sees it'); assert.equal(seenBy(true, k), 'Everybody'); assert.match(seenBy(true, { ...k, paused: true }), /nobody can pay/); assert.match(seenBy(true, { ...k, on: false, some: true }), /Only where/); assert.equal(pageWords(1440), '1 day'); assert.equal(pageWords(90), '90 minutes'); });
test('a switch can not go on while a text is missing, and prices keep their second yes', () => { const s = readFileSync(new URL('../src/pages/JoiningFees.tsx', import.meta.url), 'utf8'); for (const w of ['j.missing.length > 0', 'PendingPublish', '/admin/prices/publish', 'The store may ask for its own billing', 'Children would be asked for money']) assert.ok(s.includes(w), w); });

test('payments to look at: counted from the pages that exist, and not known is never 0', () => {
  const x = { id: 'ord_1', kind: 'tip', amount: 100, status: 'paid', at: 1, testMode: false, why: '' };
  const h = { providers: { razorpay: { stuck: 2 }, payu: { stuck: 1 } }, look: [{ ...x, twice: true }, { ...x, twice: false }] };
  const m = [{ at: 50, gateway: 'payu', result: 'refused', n: 3 }, { at: 50, gateway: 'payu', result: 'received', n: 9 }, { at: 1, gateway: 'payu', result: 'failed', n: 1 }];
  assert.deepEqual(troubles(h, m, 10), { stuck: 3, twice: 1, unclear: 1, failed: 3 });
  assert.deepEqual(troubles(null, null, 0), { stuck: null, twice: null, unclear: null, failed: null });
});
test('a kind of fee this panel has never heard of keeps the name the server gives it', () => {
  assert.deepEqual(kindWords({ kind: 'join', name: 'Verification amount', code: 'join.joining_fee' })[0], 'First account');
  assert.equal(kindWords({ kind: 'cater_join_chef', name: 'Catering: chef', code: 'join.catering_chef' })[0], 'Catering: chef');
  assert.deepEqual(kindWords({ kind: 'new_one', code: 'join.new_one' }), ['join.new_one', 'Set by another part of LoopVib']);
  assert.doesNotMatch(readFileSync(new URL('../src/pages/JoiningFees.tsx', import.meta.url), 'utf8'), /NAME\[k\.kind\]/);
});
