import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { amount, toMilli } from '../src/shop/pantryRules';
const src = (p: string) => readFileSync(new URL('../' + p, import.meta.url), 'utf8');
test('quantities go to thousandths and back without losing any', () => {
  assert.deepEqual(['', '2', '1.5', '0,25', '0.001', '1.2345', '-1', 'a', '1.'].map(toMilli), [null, 2000, 1500, 250, 1, undefined, undefined, undefined, undefined]);
  assert.deepEqual([amount(1500, 'kg'), amount(2000, 'piece'), amount(-250, 'l'), amount(0, 'g')], ['1.5 kg', '2 piece', '-0.25 l', '0 g']); for (const n of [1, 333, 1001, 999_999]) assert.equal(toMilli(amount(n, '')), n);
});
test('the page is a screen, has a door behind its switch and shows nothing while it is off', () => {
  assert.match(src('src/screens/extras/index.ts'), /ShopStorePantry/); assert.match(src('src/shop/storeKit.tsx'), /to: 'ShopStorePantry'[^}]*sw: 'shopPantry'/); assert.match(src('src/shop/StorePantry.tsx'), /useSwitch\('shopPantry'\)[\s\S]*if \(!on\) return <Off/);
});
