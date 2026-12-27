// What will you cook (shopCookFor, OFF): a product that only nearly fits is never ticked by itself, and the sum is what is ticked.
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { amountOf, startOf, type CookLine, type CookStore } from '../src/shop/cookRules.ts';
const src = (p: string) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');
const line = (part: number, v: Partial<CookLine>): CookLine => ({ part, productId: `p${part}`, variantId: null, name: 'x', size: '', price: 5000, qty: 1, most: 9, sized: true, short: false, exact: true, picture: null, ...v });
const store: CookStore = { id: 's', name: 'S', open: true, km: 1, found: 1, of: 2, lines: [line(0, { qty: 3 }), line(2, { exact: false, price: 8000 })] };
test('only the exact one is ticked', () => assert.deepEqual(startOf(store), { 0: { on: true, qty: 3 }, 2: { on: false, qty: 1 } }));
test('the sum follows the ticks', () => { const t = startOf(store); assert.deepEqual(amountOf(store, t), { n: 1, sum: 15000 }); assert.deepEqual(amountOf(store, { ...t, 2: { on: true, qty: 2 } }), { n: 2, sum: 31000 }); assert.deepEqual(amountOf(store, {}), { n: 0, sum: 0 }); });
test('every door stands behind the switch, and the page orders nothing', () => {
  for (const f of ['screens/shop/Find.tsx', 'shop/StorePage.tsx', 'screens/MyDayRecipes.tsx']) assert.match(src(f), /useSwitch\('shopCookFor'\)/, f);
  const s = src('screens/shop/Cook.tsx'); assert.match(s, /if \(!on \|\| !part\) return/); assert.ok(!/shop\.place|checkout/.test(s));
});
