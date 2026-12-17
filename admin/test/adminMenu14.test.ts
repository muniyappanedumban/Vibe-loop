import test from 'node:test';
import assert from 'node:assert/strict';
import { SECTION_OF } from '../src/adminSections.ts';
import { MENU14, PARTS14, part14, subsWithoutPart } from '../src/adminMenu14.ts';
test('the 14 parts hold every admin page once, in a sub-section the menu draws', () => {
  assert.equal(PARTS14.length, 14); assert.deepEqual(subsWithoutPart(), []);
  for (const k of Object.keys(SECTION_OF)) { const p = MENU14.of(k); assert.ok(part14(k) >= 1 && part14(k) <= 14, k); assert.ok(MENU14.subs(p).includes(MENU14.sub(k)), k); }
});
