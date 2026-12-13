import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { limitsPatch, toPaise, rupees, stateActions, reasonOk, featureName } from '../src/enterpriseDesk.ts';

const now = { brands: 5, branches: 100, people: 20, monthlySpend: 0, approvalAbove: 0 };
test('rupees typed by staff become whole paise, and odd input is refused', () => {
  assert.equal(toPaise('1,50,000'), 15000000); assert.equal(toPaise('99.5'), 9950);
  for (const bad of ['', '-5', '1e5', '12.345', 'abc', '₹100']) assert.equal(toPaise(bad), null, bad);
  assert.equal(rupees(15000000), '₹1,50,000');
});
test('only changed limits are sent; nothing typed sends nothing', () => {
  assert.equal(limitsPatch(now, {}), null); assert.equal(limitsPatch(now, { brands: '5' }), null);
  assert.deepEqual(limitsPatch(now, { brands: '8', monthlySpend: '2000' }), { brands: 8, monthlySpend: 200000 });
  assert.match(limitsPatch(now, { people: '0' }) as string, /People/); assert.match(limitsPatch(now, { monthlySpend: 'lots' }) as string, /rupee/);
});
test('a company is frozen before it is closed, and a closed one has no actions', () => {
  assert.deepEqual(stateActions('on').map(a => a[0]), ['freeze']); assert.deepEqual(stateActions('frozen').map(a => a[0]), ['resume', 'close']); assert.deepEqual(stateActions('closed'), []);
  assert.equal(reasonOk(' ab '), false); assert.equal(reasonOk('late payment'), true); assert.equal(featureName('branchMap'), 'Branch map'); assert.equal(featureName('new'), 'new');
});
test('the page calls only the contract routes and sends a reason with every change', () => {
  const src = readFileSync(new URL('../src/pages/Enterprise.tsx', import.meta.url), 'utf8');
  for (const m of src.matchAll(/['`](\/admin\/[a-z/-]+)/g)) assert.ok(m[1].startsWith('/admin/ent/'), m[1]);
  assert.match(src, /body: \{ \.\.\.body, reason \}/); assert.match(src, /filter\(\(\[k\]\) => !SPEND\.includes\(k\)\)\), reason \}/); assert.match(src, /const SPEND = \['monthlySpend', 'approvalAbove'\]/);   // vl4: a template with spending limits is refused assert.doesNotMatch(src, /VibeLoop/);
  assert.match(src, /if \(typed === null \|\| typed === undefined\) \{ say\('Cancelled/);      // vl6: Cancel on the note box must not approve
});

test('a request shows the existing business name only when it differs from the typed one', async () => {
  const { keptName } = await import('../src/enterpriseDesk.ts');
  assert.equal(keptName({ companyName: 'Test Foods Pvt Ltd', business: 'Local check shop' }), 'Local check shop');
  assert.equal(keptName({ companyName: 'Nila Foods', business: ' nila foods ' }), null);
  assert.equal(keptName({ companyName: 'Nila Foods' }), null); assert.equal(keptName({ companyName: 'Nila Foods', business: null }), null);
});
