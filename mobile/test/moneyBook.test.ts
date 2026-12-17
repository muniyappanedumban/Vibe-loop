import test from 'node:test';
import assert from 'node:assert/strict';
import { billTotal, emptyLine, lineBody, lineOf, usedPct, whole } from '../src/lib/moneyBook';

test('numbers as people type them, never through a guess', () => {
  assert.equal(whole('1.5', 3), 1500); assert.equal(whole('1,200', 0), 1200); assert.equal(whole('18', 2), 1800); assert.equal(whole('2.125', 2), null); assert.equal(whole('', 2), null); assert.equal(whole('-1', 2), null); assert.equal(whole('1e3', 2), null);
});
test('a row of a bill says which box needs a look', () => {
  const l = { ...emptyLine(), what: 'Photos', price: '1,000.50', gst: '18' };
  assert.deepEqual(lineBody(l), { body: { what: 'Photos', code: '', qty: 1000, price: 100050, off: 0, bps: 1800 } });
  for (const [v, w] of [[{ what: ' ' }, 'what'], [{ code: 'A1' }, 'code'], [{ qty: '0' }, 'qty'], [{ price: '' }, 'price'], [{ off: 'x' }, 'off'], [{ gst: '101' }, 'gst']] as const) assert.deepEqual(lineBody({ ...l, ...v }), { wrong: w });
});
test('the sum is the one of the server: each row rounded once, halves upwards', () => {
  assert.deepEqual(billTotal([{ qty: 1000, price: 10_000, off: 0, bps: 1800 }]), { base: 10_000, tax: 1800, total: 11_800 });
  assert.deepEqual(billTotal([{ qty: 1500, price: 333, off: 0, bps: 500 }, { qty: 1000, price: 10, off: 0, bps: 500 }]), { base: 510, tax: 26, total: 536 });
});
test('a draft opened again gives the same row', () => { const b = { what: 'A', code: '9983', qty: 1500, price: 33350, off: 100, bps: 1250 }; assert.deepEqual(lineBody(lineOf(b)), { body: b }); });
test('the bar of a limit is never more than full', () => { const l = { id: '', span: 'day', by: 'all', of: '', amount: 100 } as const; assert.equal(usedPct({ ...l, used: 250 }), 100); assert.equal(usedPct({ ...l, used: 79 }), 79); assert.equal(usedPct({ ...l }), 0); });
