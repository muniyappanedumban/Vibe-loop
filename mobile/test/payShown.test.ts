import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { payShown, payShownAny, PAY_KINDS } from '../src/lib/payKinds.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('a kind of payment is hidden unless the server lists it for this person', () => {
  for (const cfg of [null, undefined, {}, { pay: null }, { pay: {} }, { pay: { shown: true } }, { pay: { shown: 'tip' } }, { pay: { shown: [] } }, { features: { money: true, subscriptions: true } }]) for (const k of PAY_KINDS) assert.equal(payShown(cfg, k), false);
  const cfg = { pay: { shown: ['tip'] } };
  assert.equal(payShown(cfg, 'tip'), true); assert.equal(payShown(cfg, 'gift'), false); assert.equal(payShownAny(cfg, ['gift', 'tip']), true); assert.equal(payShownAny(cfg, []), false);
});
test('every order kind the server makes has its name here', () => {
  const dir = '../backend/app/', made = new Set<string>();
  for (const f of readdirSync(dir).filter(x => x.endsWith('.py'))) { const s = __RFS(dir + f, 'utf8'); if (!s.includes('create_order(')) continue;
    for (const m of s.matchAll(/create_order\([^\n]*?kind="([a-z_]+)"/g)) made.add(m[1]);
    if (/create_order\([^\n]*kind=(FEE_)?KIND/.test(s)) { const k = s.match(/^(?:FEE_)?KIND = "([a-z_]+)"/m); if (k) made.add(k[1]); } }
  assert.ok(made.size > 15); assert.deepEqual([...made].filter(k => !(PAY_KINDS as readonly string[]).includes(k)), []);
});
const walk = (d: string): string[] => readdirSync(d, { withFileTypes: true }).flatMap(e => (e.isDirectory() ? walk(`${d}/${e.name}`) : /\.tsx?$/.test(e.name) ? [`${d}/${e.name}`] : []));
// Still to be done by the session that owns the part; a line leaves this list when it uses the helper. Nothing is added here.
const OWNED = [/^src\/shop\//, /^src\/screens\/shop\//, /^src\/(screens\/Lift\.tsx|lib\/lift\.ts|lift\/)/, /^src\/(ads\/|screens\/Business\.tsx)/];
const PAYS = /\bcheckout\((?!path: )|<PaySheet\b|\/pay-credits|payUrl\b|'\/(rji|money)\/subscribe'/;
const ASKS = /usePayShown\(|payShownNow\(|useMoney\([^)]*'[a-z_]+'\)/;
test('every place that can take money asks the helper first', () => {
  const free = ['src/lib/api.ts', 'src/components/PaySheet.tsx', 'src/screens/JoinFee.tsx', 'src/lib/joinFee.ts', 'src/lib/adsPlan.ts'];      // api.ts only opens the page of an order already made; the sheet itself; the joining fee follows GET /me/join; adsPlan only names the fields, its page AdsPlan.tsx asks
  const bad = walk('src').filter(f => !free.includes(f) && !OWNED.some(r => r.test(f)) && PAYS.test(__RFS(f, 'utf8')) && !ASKS.test(__RFS(f, 'utf8')));
  assert.deepEqual(bad, []);
});
test('a way to a page that is only for paying stands behind the helper', () => {
  const to = /(navigate|push|go)\('(Stash|BackstagePass|Props|RjiPlans|BoostCreate)'/;
  const bad = walk('src').filter(f => to.test(__RFS(f, 'utf8')) && !/usePayShown\(|useMoney\([^)]*'[a-z_]+'\)|useBoostOn\(/.test(__RFS(f, 'utf8')) && !OWNED.some(r => r.test(f)));
  assert.deepEqual(bad, []);
});
test('lists of rows leave out the paying pages until the kind is open', async () => {
  const { sectionOn, PAID_ROUTES } = await import('../src/lib/sectionSwitches.ts'); const { setPayShown } = await import('../src/lib/payKinds.ts');
  const f = { money: true, earn: true, store: true, ads: true, tips: true } as any;
  for (const r of Object.keys(PAID_ROUTES)) { setPayShown({}); assert.equal(sectionOn(r, f), false, r); setPayShown({ pay: { shown: PAID_ROUTES[r] } }); assert.equal(sectionOn(r, f), true, r); }
  setPayShown({ pay: { shown: [], see: ['paid'] } }); assert.equal(sectionOn('MyReceipts', f), false); assert.equal(sectionOn('Payments', f), true);
  setPayShown({}); for (const r of ['Payments', 'MyReceipts', 'Purchases', 'RefundRequests', 'Subscription', 'Payouts', 'Earnings', 'CashFlow']) assert.equal(sectionOn(r, f), true, r);
});
