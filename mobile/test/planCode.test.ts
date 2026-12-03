import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { buyStep } from '../src/lib/planCode';

test('a typed code is never dropped: it is checked before anything is paid', () => {
  assert.equal(buyStep(true, 'p', 'DIWALI', null), 'check'); assert.equal(buyStep(true, 'p', 'DIWALI2', 'DIWALI'), 'check');
  assert.deepEqual(buyStep(true, 'p', ' DIWALI ', 'DIWALI'), { planId: 'p', coupon: 'DIWALI' });
  for (const c of ['', '  ']) assert.deepEqual(buyStep(true, 'p', c, null), { planId: 'p' });
  assert.deepEqual(buyStep(false, 'p', 'DIWALI', 'DIWALI'), { planId: 'p' });   // switched off meanwhile
});
test('the button asks buyStep and stops when the code still has to be checked', () => {
  const src = readFileSync(new URL('../src/components/PlanBuy.tsx', import.meta.url), 'utf8');
  assert.match(src, /const buy = \(\) => \{ const b = buyStep\(on, planId, code, offer\?\.code \?\? null\); if \(b === 'check'\) check\(\); else onBuy\(b\); \};/); assert.equal(src.match(/onBuy\(/g)!.length, 1);
});
