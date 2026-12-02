import { test } from 'node:test';
import assert from 'node:assert/strict';
import { addPage, isOver, mayAsk, mayForget, orderLine, stateWord, total } from '../src/lib/onetapRules.ts';

const o = (id: string, state = 'placed', x: any = {}) => ({ id, app: 'food', state, total: 12345, currency: 'INR', ref: null, at: 1, updatedAt: 1, ...x });
test('an unknown or new state is never called placed or finished', () => {
  for (const s of ['unknown', '', 'paid', 'toString', 'constructor']) { assert.equal(typeof stateWord(s), 'string'); assert.notEqual(stateWord(s), 'Placed'); assert.notEqual(stateWord(s), 'Finished'); assert.ok(!isOver(s)); }
  assert.equal(stateWord('unknown'), 'Result not known yet'); assert.equal(stateWord('refused'), 'Not placed');
});
test('asking needs a connection and an open result', () => { assert.ok(mayAsk(o('a', 'unknown'), true)); assert.ok(!mayAsk(o('a', 'unknown'), false)); assert.ok(!mayAsk(o('a', 'done'), true)); });
test('only a finished one can be removed', () => { for (const s of ['unknown', 'placed', 'accepted', 'on_the_way']) assert.ok(!mayForget(o('a', s))); for (const s of ['done', 'cancelled', 'refused']) assert.ok(mayForget(o('a', s))); });
test('money', () => { assert.equal(total(o('a')), '₹123.45'); assert.equal(total(o('a', '', { currency: 'USD' })), 'USD 123.45'); for (const v of [null, NaN, -1, '5']) assert.equal(total(o('a', '', { total: v })), ''); assert.equal(total(o('a', '', { currency: '' })), ''); assert.equal(total(o('a', '', { total: 0 })), '₹0.00'); });
test('count line keeps unknown apart', () => { assert.equal(orderLine(0, 0), 'No orders or rides yet'); assert.equal(orderLine(1, 0), '1 order or ride'); assert.match(orderLine(2, 1), /^2 orders and rides\. 1 with a result that isn't known yet$/); });
test('a page adds at the end and refreshes a row seen again', () => { const r = addPage([o('a'), o('b')], [o('b', 'done'), o('c')]); assert.deepEqual(r.map(x => [x.id, x.state]), [['a', 'placed'], ['b', 'done'], ['c', 'placed']]); });

test('R111: a partner app name comes from the server; nothing hard-codes a company name', async () => {
  const { nameOf, namesFrom } = await import('../src/lib/onetapRules');
  assert.equal(nameOf('food', 'Server Name'), 'Server Name'); assert.equal(nameOf('food'), 'Food partner'); assert.equal(nameOf('ride'), 'Ride partner'); assert.equal(nameOf('x'), 'x');
  assert.deepEqual(namesFrom([{ app: 'food', name: 'Annam' }, { app: 'ride', name: '' }]), { food: 'Annam' }); assert.deepEqual(namesFrom(null), {});
});
