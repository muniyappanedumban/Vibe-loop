import test from 'node:test';
import assert from 'node:assert/strict';
import { canAnswer, canRewrite, canSend, canWithdraw, linesOf, paiseOf, total, typed, type Quote } from '../src/lib/brandDeals';
test('an amount is read exactly or not at all', () => {
  assert.equal(paiseOf('₹5,000'), 500000); assert.equal(paiseOf('99.5'), 9950); assert.equal(paiseOf('0.07'), 7); assert.equal(paiseOf('0'), 0);
  for (const s of ['', 'abc', '-5', '1.234', '1e5', '999999999']) assert.equal(paiseOf(s), null, s);
});
test('an empty line is left out, a half filled one stops the form', () => {
  assert.deepEqual(linesOf([{ what: ' One video ', price: '5000' }, { what: '', price: '' }], false), [{ what: 'One video', pricePaise: 500000 }]);
  assert.equal(linesOf([{ what: 'One video', price: '' }], false), null); assert.deepEqual(linesOf([{ what: 'One video', price: '' }], true), [{ what: 'One video', pricePaise: null }]);
  assert.equal(linesOf([{ what: '', price: '10' }], true), null); assert.equal(linesOf([{ what: 'A story', price: 'ten' }], true), null); assert.equal(linesOf([{ what: 'A story', price: '0' }], true), null);
  assert.equal(total([{ pricePaise: 5 }, { pricePaise: null }]), 5); assert.deepEqual(linesOf(typed([{ what: 'ab', pricePaise: 9950 }]), false), [{ what: 'ab', pricePaise: 9950 }]);
});
test('only the brand answers, only the creator sends or takes back', () => {
  const q = (mine: boolean, state: Quote['state']) => ({ mine, state } as Quote);
  assert.equal(canAnswer(q(false, 'sent')), true); assert.equal(canAnswer(q(true, 'sent')), false); assert.equal(canAnswer(q(false, 'ended')), false);
  assert.equal(canSend(q(true, 'draft')), true); assert.equal(canSend(q(true, 'sent')), false); assert.equal(canWithdraw(q(true, 'agreed')), false); assert.equal(canRewrite(q(true, 'agreed')), false); assert.equal(canRewrite(q(true, 'declined')), true);
});
