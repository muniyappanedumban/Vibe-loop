import test from 'node:test';
import assert from 'node:assert/strict';
import { bodyOf, emptyDraft, toPaise, unequal } from '../src/brandBooks.ts';
test('rupees as they are typed', () => { assert.equal(toPaise('1,20,000.50'), 12_000_050); for (const x of ['', '0', '-5', '1.005', 'ten']) assert.equal(toPaise(x), null); });
test('a row says what is missing', () => {
  const d = { ...emptyDraft('2026-12-17'), category: 'Sales', amount: '10' }; assert.ok('row' in bodyOf(d, '2026-12-17')); assert.equal((bodyOf(d, '2026-12-17') as any).row.amount, 1000);
  for (const v of [{ day: '' }, { category: '' }, { amount: 'x' }, { day: '2026-12-18' }]) assert.ok('wrong' in bodyOf({ ...d, ...v }, '2026-12-17')); assert.ok('row' in bodyOf({ ...d, day: '2026-12-18', due: true }, '2026-12-17'));
});
test('two books that differ are named', () => { const x = { seller: 'A', buyer: 'B', sold: 100, bought: 100, same: true }; assert.deepEqual(unequal([x]), []); assert.equal(unequal([{ ...x, bought: 50, same: false }]).length, 1); });
