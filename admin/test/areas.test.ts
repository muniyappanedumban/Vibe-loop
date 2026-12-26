import test from 'node:test';
import assert from 'node:assert/strict';
import { areaOfPage, isOpen, whyNot, type Area } from '../src/areas.ts';
const L: Area[] = ['shop', 'go', 'play', 'safe'].map(id => ({ id, name: id, note: '', pages: [id + 'Home'], always: id === 'safe' }));
test('an area is open until it is closed', () => { assert.equal(isOpen(undefined, 'shop'), true); assert.equal(isOpen({ shop: false }, 'shop'), false); });
test('Safe stays, and three parts stay open', () => {
  assert.match(whyNot(L, {}, 'safe', 3), /always/); assert.equal(whyNot(L, {}, 'shop', 3), ''); assert.match(whyNot(L, { shop: false }, 'go', 3), /3 parts/); assert.equal(whyNot(L, { shop: false }, 'shop', 3), '');
});
test('a page knows its area', () => assert.equal(areaOfPage(L, 'goHome')?.id, 'go'));
