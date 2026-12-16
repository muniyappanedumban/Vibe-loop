import test from 'node:test';
import assert from 'node:assert/strict';
import { bindingsOf, codeOf, coloursOf, jobsOf, onceKey, papersOf, type Prices } from '../src/lib/shopPrintRules';
const none: Prices = { a4Black: null, a4Colour: null, a3Black: null, a3Colour: null, photo: null, scan: null, spiral: null, staple: null, cover: null };
test('only what has a price is offered; a price of zero is a price', () => {
  assert.deepEqual(jobsOf(none), []); const p = { ...none, a4Black: 100, a3Colour: 0, staple: 0 };
  assert.deepEqual(papersOf(p), ['a4', 'a3']); assert.deepEqual(coloursOf(p, 'a4'), [false]); assert.deepEqual(coloursOf(p, 'a3'), [true]);
  assert.deepEqual(jobsOf(p), ['print', 'copy']); assert.deepEqual(jobsOf({ ...none, photo: 1500 }), ['photo']); assert.deepEqual(bindingsOf(p), ['staple']);
});
test('a code is six numbers, scanned or typed; a key fits the server', () => {
  assert.equal(codeOf('LVC-012345'), '012345'); assert.equal(codeOf(' 012 345 '), '012345'); assert.equal(codeOf('https://x.in/012345'), null); assert.equal(codeOf('12345'), null);
  assert.match(onceKey(), /^[\w-]{8,60}$/);
});
