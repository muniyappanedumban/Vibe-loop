import { test } from 'node:test';
import assert from 'node:assert/strict';
import { whyLine, rupees, pointsOf, type Tool } from '../src/lib/rajiBusiness';

const t = (x: Partial<Tool>): Tool => ({ id: 'describe', name: 'Product description', sub: 'Your points', open: null, params: null, access: 'free', on: true, why: null, left: null, ...x });
test('a tool that is off says why in plain words', () => {
  assert.equal(whyLine(t({ on: false, why: 'admin' })), 'Switched off by LoopVib'); assert.equal(whyLine(t({ on: false, why: 'you' })), 'You switched this off');
  assert.equal(whyLine(t({ on: false, why: 'plan' })), 'In the business plan'); assert.match(whyLine(t({ on: false, why: 'limit' })), /tomorrow/);
});
test('a counted tool shows what is left; an uncounted one only its line', () => { assert.equal(whyLine(t({ left: 3 })), 'Your points · 3 left today'); assert.equal(whyLine(t({})), 'Your points'); });
test('prices and points', () => {
  assert.equal(rupees(19900), '₹199'); assert.equal(rupees(19950), '₹199.50'); assert.equal(rupees(0), '₹0');
  assert.deepEqual(pointsOf(' fresh daily \n\n pure ghee\n'), ['fresh daily', 'pure ghee']); assert.equal(pointsOf(Array(12).fill('a').join('\n')).length, 8);
});
