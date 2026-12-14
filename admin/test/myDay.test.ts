import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { PART_NAMES, ingredientsOf, paiseOf, partLine, recipeState, slugOf, yearlyAfterDiscount, type Part, type Plan, type Recipe } from '../src/myDay.ts';

const plan: Plan = { on: false, month: 9900, year: 99000, trialDays: 7, discountPct: 10 };
const part = (p: Partial<Part>): Part => ({ access: 'free', freeUses: 0, price: 0, minAge: 13, ...p });

test('rupees typed by the admin become whole paise, or nothing', () => {
  assert.equal(paiseOf('99'), 9900); assert.equal(paiseOf('₹ 9.50'), 950); assert.equal(paiseOf('0'), 0);
  for (const bad of ['', 'abc', '9.999', '-5', '1e3', '99999999']) assert.equal(paiseOf(bad), null, bad);
  assert.equal(yearlyAfterDiscount(plan), 89100);
});

test('one line says what people get, and says when nobody can get it', () => {
  assert.equal(partLine('move', part({}), plan), 'Free for everyone aged 13+.');
  assert.match(partLine('yoga', part({ access: 'plan' }), plan), /not offered yet, so nobody but staff/);
  assert.equal(partLine('yoga', part({ access: 'plan' }), { ...plan, on: true }), 'Only with the My Day plan, aged 13+.');
  assert.equal(partLine('planner', part({ access: 'paid', freeUses: 1, price: 900 }), plan), '1 free use a day, then ₹9 for a day, aged 13+.');
  assert.match(partLine('planner', part({ access: 'paid', freeUses: 0 }), plan), /^No free uses, then a price that is not set yet \(nobody can buy it\)/);
});

test('recipes: state, ingredients and the short name', () => {
  const r = { checkedBy: null, published: true } as Recipe;
  assert.equal(recipeState(r), 'waiting');                                    // published without a check is still hidden
  assert.equal(recipeState({ ...r, checkedBy: { name: 'A', role: 'cook', by: 'x', at: 1 }, published: false }), 'checked');
  assert.equal(recipeState({ ...r, checkedBy: { name: 'A', role: 'cook', by: 'x', at: 1 } }), 'shown');
  assert.deepEqual(ingredientsOf('1 cup Raw rice\n0.5 cup Moong dal\n\nPepper'), [{ qty: 1, unit: 'cup', name: 'Raw rice' }, { qty: 0.5, unit: 'cup', name: 'Moong dal' }, { qty: null, unit: '', name: 'Pepper' }]);
  assert.equal(slugOf('  Ven Pongal (easy)! '), 'ven-pongal-easy');
});

test('every server part has a name, the page is registered, and it asks for a reason', () => {
  const server = readFileSync(new URL('../../backend/app/my_day.py', import.meta.url), 'utf8');
  const ids = [...server.slice(server.indexOf('PARTS = {'), server.indexOf('ADULT_PARTS = ')).matchAll(/"(\w+)": \("myDay\w+", \[/g)].map(m => m[1]);
  assert.equal(ids.length, 18); assert.deepEqual(ids.filter(i => !PART_NAMES[i]), []); assert.equal(Object.keys(PART_NAMES).length, ids.length);
  const app = readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8'); const page = readFileSync(new URL('../src/pages/MyDay.tsx', import.meta.url), 'utf8');
  assert.match(app, /\['myday', 'My Day'\]/); assert.match(app, /myday: 'config\.read'/); assert.match(app, /myday: MyDayPage/);
  assert.equal((page.match(/reason: r\.trim\(\)/g) ?? []).length, 3);        // switch, parts, prices
  assert.doesNotMatch(page, /₹\s*\d/);                                         // no price is written into the page
});
