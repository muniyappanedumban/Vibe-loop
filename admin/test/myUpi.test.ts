// Payments page: plain faults, prices, one switch at a time, and only changed payment ways are sent.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { changedModes, flipWay, toPaise, upiFault, wayOn, type Methods } from '../src/myUpi';

test('a UPI ID is checked in plain words', () => {
  for (const ok of ['', 'name@bank', '9876543210@ybl', 'my.shop-1@okaxis']) assert.equal(upiFault(ok), '', ok);
  assert.match(upiFault('9876543210'), /phone number/); assert.match(upiFault('name'), /has an @/); assert.match(upiFault('me@shop.com'), /e-mail/); assert.ok(upiFault('a b@bank'));
});
test('a price is read in rupees, and nothing else is guessed', () => {
  assert.equal(toPaise('99'), 9900); assert.equal(toPaise('₹1,299.50'), 129950); for (const x of ['', '0', '-5', '1e3', '12.345', 'abc', '99999999']) assert.equal(toPaise(x), null, x);
});
test('each way is one switch; the last of a group closes the group', () => {
  const m = { upi: { enabled: true, intent: true, collect: false, qr: false, maxPerTxn: 1 }, card: true, cardTypes: { debit: true, credit: true }, netbanking: true, wallet: false, minOrder: 1, maxOf: { card: 0, netbanking: 0, wallet: 0 } } as Methods;
  assert.deepEqual(flipWay(m, 'intent'), { upi: { enabled: false } }); assert.deepEqual(flipWay(m, 'qr'), { upi: { intent: true, collect: false, qr: true, enabled: true } });
  assert.deepEqual(flipWay(m, 'credit'), { card: true, cardTypes: { debit: true, credit: false } }); assert.deepEqual(flipWay({ ...m, cardTypes: { debit: true, credit: false } }, 'debit'), { card: false, cardTypes: { debit: false, credit: false } });
  assert.deepEqual(flipWay({ ...m, card: false }, 'debit'), { card: true, cardTypes: { debit: true, credit: false } }); assert.deepEqual(flipWay(m, 'wallet'), { wallet: true }); assert.equal(wayOn({ ...m, card: false }, 'debit'), false);
});
test('only changed kinds are sent; a kind paid to the seller stays', () => {
  const kinds = [{ kind: 'a', mode: 'gateway' }, { kind: 'b', mode: 'direct' }, { kind: 'c', mode: 'seller' }];
  assert.deepEqual(changedModes(kinds, new Set(['a'])), { a: 'direct', b: 'gateway' }); assert.deepEqual(changedModes(kinds, new Set(['b'])), {});
});
test('no page asks for a right that does not exist (25 Dec: "finance" hid the UPI buttons from everybody)', () => {
  const dir = new URL('../src/pages/', import.meta.url);
  for (const f of readdirSync(dir)) for (const m of readFileSync(new URL(f, dir), 'utf8').matchAll(/(?:perms|may)\.includes\('([a-z_.]+)'\)/g)) assert.ok(m[1].includes('.'), `${f}: ${m[1]}`);
});
