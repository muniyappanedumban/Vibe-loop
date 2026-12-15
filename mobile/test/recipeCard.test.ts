import { test } from 'node:test';
import assert from 'node:assert/strict';
import { LOOKS } from '../src/lib/designKinds.ts';
import { cardPixels, recipeCard } from '../src/lib/recipeCard.ts';
const W = { meta: 'Veg · 30 minutes', checked: 'Checked by Meena', serves: 'Serves 2', ingredients: 'Ingredients', steps: 'Steps' };
const R = (n: number, s: string) => ({ slug: 'x', title: 'Ven pongal', diet: 'veg', region: 'Tamil Nadu', minutes: 30, goals: [], servings: 2, checkedBy: { name: 'Meena', role: '' }, energy: { low: 111, high: 222, source: '' },
  ingredients: Array.from({ length: n }, (_, i) => ({ name: `Thing ${i}`, qty: 1, unit: 'cup' })), steps: Array.from({ length: n }, () => s) });
test('nothing is cut, all of it is on the page, and the energy estimate is left out', () => {
  for (const [n, s] of [[1, 'Mix.'], [30, 'Stir the rice slowly until it is soft and thick '.repeat(8).trim()], [12, 'அரிசியை மெதுவாக கிளறவும் '.repeat(6).trim()]] as const) for (const photo of [false, true]) {
    const { ops, h } = recipeCard(R(n, s), W, LOOKS[0], photo); const words = ops.filter(o => o.t === 'text') as any[];
    assert.ok(words.every(o => !o.text.endsWith('…') && o.y > 0 && o.y < h)); assert.equal(words.filter(o => o.text === `${n}.`).length, 1); assert.ok(words.some(o => o.text.includes(`Thing ${n - 1}`)));
    assert.ok(!words.some(o => /111|222|kcal/.test(o.text))); assert.equal(ops.some(o => o.t === 'photo'), photo); const p = cardPixels(h); assert.ok(p.width <= 2600 && p.height <= 2600 && p.width >= 50);
  }
});
