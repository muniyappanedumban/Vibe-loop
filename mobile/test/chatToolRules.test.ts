import test from 'node:test';
import assert from 'node:assert/strict';
import { paiseOf, topicsOf } from '../src/lib/chatToolRules';
test('typed rupees become paise, exactly', () => {
  assert.equal(paiseOf('250'), 25000); assert.equal(paiseOf('1,250.5'), 125050); assert.equal(paiseOf('0.29'), null); assert.equal(paiseOf('19.99'), 1999); assert.equal(paiseOf('10.999'), null); assert.equal(paiseOf('abc'), null);
});
test('topics: split by comma, small letters, each once, at most eight', () => {
  assert.deepEqual(topicsOf(' Cricket, farming,cricket,, '), ['cricket', 'farming']); assert.equal(topicsOf('a1,a2,a3,a4,a5,a6,a7,a8,a9').length, 8);
});
