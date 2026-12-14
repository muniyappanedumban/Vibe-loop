import test from 'node:test';
import assert from 'node:assert/strict';
import { ingredientLine, listPath, servingsIn, toBuy } from '../src/lib/myDayRecipes.ts';

test('an ingredient line never invents an amount', () => {
  assert.equal(ingredientLine({ name: 'Raw rice', qty: 1.5, unit: 'cup' }), '1.5 cup Raw rice');
  assert.equal(ingredientLine({ name: 'Salt', qty: null, unit: 'tsp' }), 'Salt');
  assert.equal(ingredientLine({ name: 'Eggs', qty: 2 }), '2 Eggs');
  assert.equal(ingredientLine({ name: 'Oil', qty: 0.3333, unit: 'cup' }), '0.33 cup Oil');
});
test('the list address carries only the filters that are set', () => {
  assert.equal(listPath({}), '/myday/recipes');
  assert.equal(listPath({ diet: 'veg', region: 'Tamil Nadu', maxMinutes: 30 }), '/myday/recipes?diet=veg&region=Tamil%20Nadu&maxMinutes=30');
});
test('servings stay between 1 and 20; the shopping lines follow the ingredients', () => {
  assert.equal(servingsIn(0), 1); assert.equal(servingsIn(99), 20); assert.equal(servingsIn(3.4), 3);
  assert.deepEqual(toBuy({ ingredients: [{ name: 'Salt' }, { name: 'Rice', qty: 1, unit: 'cup' }] } as any), ['Salt', '1 cup Rice']);
});
