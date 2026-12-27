import test from 'node:test';
import assert from 'node:assert/strict';
import { paysOf, rowsOf, shopTaxProblem, stepsOf } from '../src/shopTaxModel.ts';

test('nothing is filled in, and a rule needs its rate, its stores and the accountant', () => {
  const p = paysOf(); assert.deepEqual(p, { food: { on: false, bps: null, kinds: [] }, delivery: { on: false, bps: null } }); assert.equal(shopTaxProblem(p, [], ''), '');
  const food = { ...p, food: { on: true, bps: null as number | null, kinds: ['kitchen'] } }; assert.match(shopTaxProblem(food, undefined, 'CA'), /rate for food/);
  food.food.bps = 500; assert.match(shopTaxProblem(food, undefined, ' '), /accountant/); assert.equal(shopTaxProblem(food, undefined, 'CA 9'), '');
  assert.match(shopTaxProblem({ ...food, food: { ...food.food, kinds: [] } }, undefined, 'CA'), /kinds of store/); assert.match(shopTaxProblem({ ...p, delivery: { on: true, bps: null } }, undefined, 'CA'), /delivery/);
});
test('price rules go to the server in paise and come back the same', () => {
  const s = { cloth: { upTo: 100050, bps: 500, aboveBps: 1800 } }; assert.deepEqual(stepsOf(rowsOf(s)), s); assert.equal(shopTaxProblem(undefined, rowsOf(s), 'CA'), '');
  assert.match(shopTaxProblem(undefined, [{ kind: 'cloth', upTo: '', bps: '500', above: '1800' }], 'CA'), /every field/); assert.match(shopTaxProblem(undefined, [...rowsOf(s), ...rowsOf(s)], 'CA'), /One price rule/); assert.match(shopTaxProblem(undefined, rowsOf(s), ''), /accountant/);
});
