import test from 'node:test'; import assert from 'node:assert/strict';
import { readCounts } from '../src/geoCounts';
test('the official numbers: every state once, or a plain reason', () => {
  const c = ['KA', 'GA'];
  assert.deepEqual(readCounts('ka, 31,1354\n\nGA,2,96', c), { KA: { districts: 31, pincodes: 1354 }, GA: { districts: 2, pincodes: 96 } });
  assert.equal(readCounts('KA,31,1354', c), 'Still missing: GA'); assert.equal(readCounts('KA,31,1354\nKA,3,5', c), 'KA is there twice');
  assert.match(String(readCounts('XX,1,1', c)), /XX/); assert.match(String(readCounts('KA 31', c)), /KA 31/);
});
