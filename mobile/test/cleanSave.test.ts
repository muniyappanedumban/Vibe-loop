import { test } from 'node:test';
import assert from 'node:assert/strict';
import { cleanLine } from '../src/lib/cleanSave.ts';
const S = { on: true, usedToday: 0, freePerDay: 0, freeLeft: 0, unlimited: false, paid: true, nextPaise: 0, ads: false };
test('the line says what this save costs, in order: plan, free, pack, price', () => {
  assert.equal(cleanLine({ ...S, unlimited: true, freeLeft: null }), 'Included for you'); assert.equal(cleanLine({ ...S, freeLeft: 1, credits: 4 }), '1 free one left today');
  assert.equal(cleanLine({ ...S, credits: 4, nextPaise: 500 }), '4 left in your pack'); assert.match(cleanLine({ ...S, nextPaise: 500 }), /₹5/); assert.equal(cleanLine(S), 'Not part of your plan');
});
