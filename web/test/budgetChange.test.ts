import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { canChangeBudget, newBudget } from '../src/budgetModel.ts';
import { BRAND_STOP, GUIDE } from '../src/guide21.ts';
const c = { budget: 100000, spent: 20000 };
test('a running budget: shown only with its switch and for a campaign that can change', () => {
  assert.equal(canChangeBudget({ adsBudgetChange: true }, 'active'), true); assert.equal(canChangeBudget({}, 'active'), false); assert.equal(canChangeBudget({ adsBudgetChange: true }, 'draft'), false);
  assert.equal(newBudget('₹1,500.50', 'festival week', c), 150050); assert.match(String(newBudget('1000', 'festival', c)), /already/); assert.match(String(newBudget('199', 'festival', c)), /spent/); assert.match(String(newBudget('1500', 'hm', c)), /why/);
});
test('a company names its brand before it goes on', () => {
  assert.equal(GUIDE[BRAND_STOP].title, 'Brand'); const p = readFileSync(new URL('../src/pages.tsx', import.meta.url), 'utf8');
  assert.match(p, /noBrand && stop >= BRAND_STOP\)/); assert.match(p, /required=\{adv\.needsBrand === true\}/); assert.match(p, /if \(noBrand\) \{ setStep\(0\)/);
});
