import test from 'node:test'; import assert from 'node:assert/strict';
import { isOffButton, offWords } from '../src/buttonsOff.ts';
test('only the buttons of this website that are off, by label or words', () => {
  const off = offWords({ buttons: { AdsWebsite: { 'Add note': false, Ask: true }, '*': { Share: false } } }); assert.deepEqual([...off], ['Add note']);
  assert.equal(isOffButton(off, null, '  Add \n note '), true); assert.equal(isOffButton(off, 'Add note', '+'), true); assert.equal(isOffButton(off, null, 'Add notes'), false); assert.equal(offWords(null).size, 0);
});
