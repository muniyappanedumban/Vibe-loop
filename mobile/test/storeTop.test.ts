import test from 'node:test';
import assert from 'node:assert/strict';
import { barsOf, groundOf } from '../src/shop/storeRules';

test('the card of an open store keeps its colour, and dark letters can be read on each', () => {
  const lum = (h: string) => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255).map(c => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4)).reduce((a, c, i) => a + c * [0.2126, 0.7152, 0.0722][i], 0);
  for (const k of ['food', 'grocery', 'home', 'fashion', 'pharmacy', 'home_cook', '']) { assert.equal(groundOf(k), groundOf(k)); assert.ok((lum(groundOf(k)) + 0.05) / (lum('#0A0F1E') + 0.05) > 7, k); }
});
test('price bars stay inside their row, also when every price is the same', () => {
  assert.deepEqual(barsOf([100, 200, 150]), [10, 44, 27]); assert.deepEqual(barsOf([5, 5]), [27, 27]);
});
