import { test } from 'node:test';
import assert from 'node:assert/strict';
import { captionMax, countWord, LONG_THOUGHT } from '../src/lib/glowGaps.ts';
import { sectionOn } from '../src/lib/sectionSwitches.ts';

test('a thought is long only while longThoughts is on (L1146)', () => {
  assert.equal(captionMax('thought', false), 2200); assert.equal(captionMax('thought', true), LONG_THOUGHT);
  assert.equal(captionMax('post', true), 2200); assert.equal(captionMax('story', true), 200);
});

test('one view, never "1 views" (L1807)', () => {
  assert.equal(countWord(1, 'view', 'views'), '1 view'); assert.equal(countWord(0, 'view', 'views'), '0 views');
  assert.equal(countWord(undefined, 'view', 'views'), '0 views'); assert.equal(countWord(2, 'share', 'shares'), '2 shares');
});

test('the new Glow screens stay closed unless their switch is exactly true', () => {
  for (const [route, key] of [['FestivalFlow', 'festivalFlow'], ['FoodieStreets', 'foodieStreets'], ['MostLists', 'mostLists'], ['LookSearch', 'lookSearch'], ['ProfilePreview', 'profilePreview'], ['ThoughtChain', 'thoughtChains']]) {
    assert.equal(sectionOn(route, {}), false, route); assert.equal(sectionOn(route, undefined), false, route);
    assert.equal(sectionOn(route, { [key]: 1 as any }), false, route); assert.equal(sectionOn(route, { [key]: true }), true, route);
  }
});
