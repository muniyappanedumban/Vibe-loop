import test from 'node:test';
import assert from 'node:assert/strict';
import { needsPlan, sayOpen, type AdsPlan } from '../src/adsPlanModel.ts';
const P = (x: Partial<AdsPlan>): AdsPlan => ({ on: true, open: false, why: 'plan', until: null, owner: true, replaces: null, waiting: null, pausedAds: 0, plans: [], ...x });
test('only paid tools wait for a plan', () => {
  for (const r of [['create'], ['campaigns', 'new'], ['campaigns', 'c1', 'edit'], ['easy']]) assert.equal(needsPlan(P({}), r), true, r.join('/'));
  for (const r of [[], ['campaigns'], ['campaigns', 'c1'], ['billing'], ['invoices'], ['leads'], ['support'], ['analytics']]) assert.equal(needsPlan(P({}), r), false, r.join('/'));
  for (const p of [null, undefined, P({ open: true }), P({ on: false })]) assert.equal(needsPlan(p, ['create']), false);
});
test('the end date is the Indian day', () => { assert.match(sayOpen(P({ open: true, until: Date.UTC(2026, 11, 31, 20) })), /1 Jan 2027/); assert.match(sayOpen(P({ open: true })), /^Open, here/); });
test('a plan or a tool that could not be read is not called "no plan needed" or "closed", and an offer never posts twice', async () => {
  const { readFileSync } = await import('node:fs'); const src = (f: string) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');
  assert.match(src('ui.tsx'), /status === 403 \|\| e\.status === 404\)\) return null; throw e;/);
  const plan = src('adsPlan.tsx'); assert.ok(plan.indexOf('q.error && !p') > 0 && plan.indexOf('q.error && !p') < plan.indexOf('No plan is needed'));
  const tools = src('adTools.tsx'); assert.equal((tools.match(/if \(o\.error\) return/g) ?? []).length, 2); assert.match(tools, /let id = posted; if \(!id\)/);
});
