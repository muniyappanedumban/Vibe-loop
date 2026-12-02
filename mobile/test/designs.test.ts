import { test } from 'node:test';
import assert from 'node:assert/strict';
import { pickDesign } from '../src/theme/designs.ts';
const L = { social: {}, chat: {} } as any;
const d = (looks: any, def: any = 'stage', userChoice = true) => ({ default: def, userChoice, looks });
test('nothing sent: no design', () => { for (const x of [null, undefined, d({})]) assert.equal(pickDesign(x as any, 'aura'), null); });
test('the admin default, unless the person may choose', () => { const b = { stage: L, aura: L }; assert.equal(pickDesign(d(b, 'aura'), null), 'aura'); assert.equal(pickDesign(d(b), 'aura'), 'aura'); assert.equal(pickDesign(d(b, 'stage', false), 'aura'), 'stage'); });
test('a choice that was switched off falls back', () => { assert.equal(pickDesign(d({ stage: L }), 'aura'), 'stage'); assert.equal(pickDesign(d({ aura: L }, 'stage'), 'stage'), 'aura'); });
test('a damaged choice or a half look is ignored', () => { assert.equal(pickDesign(d({ stage: L, aura: L }), 'comic'), 'stage'); assert.equal(pickDesign(d({ stage: { social: {} }, aura: L }), null), 'aura'); });
test('four designs: Tiles, and today\'s look as a choice or the default', () => {
  const b = { stage: L, tiles: L, aura: L };
  assert.equal(pickDesign(d(b), 'tiles'), 'tiles'); assert.equal(pickDesign(d(b), 'current'), null);
  assert.equal(pickDesign(d(b, 'current'), null), null); assert.equal(pickDesign(d(b, 'current', false), 'aura'), null);
  assert.equal(pickDesign(d(b, 'stage', false), 'current'), 'stage');
});
