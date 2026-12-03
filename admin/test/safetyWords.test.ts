import { test } from 'node:test';
import assert from 'node:assert/strict';
import { changes, lines } from '../src/safetyWords.ts';
const w = { lists: { gambling: ['satta matka'], terrorism: ['join isis'] }, allow: ['bath bomb'], categories: ['terrorism', 'gambling'], on: false };
test('lines are tidied the way the server keeps them', () => assert.deepEqual(lines(' Satta   Matka \n\nsatta matka\nGanja + sale'), ['satta matka', 'ganja + sale']));
test('only changed lists are sent', () => {
  assert.equal(changes(w, {}), null); assert.equal(changes(w, { gambling: 'Satta matka\n' }), null);
  assert.deepEqual(changes(w, { gambling: 'betting id', terrorism: 'join isis' }), { lists: { gambling: ['betting id'] } });
  assert.deepEqual(changes(w, { allow: '' }), { lists: {}, allow: [] });
});
