import test from 'node:test';
import assert from 'node:assert/strict';
import { lastPhotos, nextStage, type Step } from '../src/lib/orderProofRules';
const s = (stage: Step['stage'], at: number): Step => ({ stage, at, checks: [], photos: ['a'] });
test('the shop is led to the next step, and back to packing when the buyer says no', () => {
  assert.equal(nextStage({ steps: [], answer: null, canAdd: ['before'] }), 'before');
  assert.equal(nextStage({ steps: [s('before', 1)], answer: null, canAdd: ['before', 'packed'] }), 'packed');
  assert.equal(nextStage({ steps: [s('before', 1), s('packed', 2)], answer: { right: false, text: 'x', at: 3 }, canAdd: ['before', 'packed', 'pickup', 'delivered'] }), 'packed');
  assert.equal(nextStage({ steps: [s('before', 1), s('packed', 2)], answer: { right: true, text: '', at: 3 }, canAdd: ['before', 'packed', 'pickup', 'delivered'] }), 'pickup');
  assert.equal(nextStage({ steps: [], answer: null, canAdd: [] }), null);
});
test('the chat shows the newest photos of each step, and the buyer nothing before they were sent', () => {
  assert.deepEqual(lastPhotos({ role: 'buyer', steps: [s('before', 1)] }), []);
  assert.deepEqual(lastPhotos({ role: 'shop', steps: [s('before', 1), s('packed', 2), s('packed', 5)] }).map(x => x.at), [1, 5]);
});
