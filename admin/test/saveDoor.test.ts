import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { asksRegistry, changesOf, hasWhy, needs, withReason } from '../src/saveDoor.ts';

const sens = (k: string) => ({ payments: 'money', privateChats: 'protected', games: 'normal' }[k]);

test('a change about money, keys or staff rights asks why; an ordinary setting does not', () => {
  for (const [m, p] of [['PUT', '/admin/money/settings'], ['PUT', '/admin/roles/support'], ['POST', '/admin/roles/support/reset'], ['PUT', '/admin/integrations'], ['PUT', '/admin/gst/codes'], ['DELETE', '/admin/custom-roles/desk'],
    ['POST', '/admin/access/grants'], ['PUT', '/admin/earn/settings'], ['PUT', '/admin/kyc/settings'], ['PUT', '/admin/staff/u1/scope'], ['PUT', '/admin/ads/policy']]) assert.equal(needs(m, p, { x: 1 }).why, true, `${m} ${p}`);
  for (const [m, p] of [['GET', '/admin/money/settings'], ['PUT', '/admin/company'], ['PUT', '/admin/help/categories'], ['PUT', '/admin/work-meta/orgs/o1'], ['POST', '/admin/money/coupons']]) assert.equal(needs(m, p, { x: 1 }).why, false, `${m} ${p}`);
  assert.equal(needs('PUT', '/admin/early-access/settings', { pricePaise: 100 }).why, true); assert.equal(needs('PUT', '/admin/early-access/settings', { maxHours: 4 }).why, false);
});

test('trying, reading, drafts and one case of a queue are never asked', () => {
  for (const [m, p] of [['POST', '/admin/integrations/razorpay/test'], ['POST', '/admin/prices/simulate'], ['PUT', '/admin/prices/chat.pro'], ['DELETE', '/admin/prices/chat.pro/draft'], ['POST', '/admin/payouts/p1/decide'], ['PUT', '/admin/money/refunds/r1'], ['POST', '/admin/money/reconcile'], ['PUT', '/admin/config/base/draft']])
    assert.deepEqual(needs(m, p, { x: 1 }), { why: false, high: [], word: 'SAVE' }, `${m} ${p}`);
});

test('nobody is asked twice, and a note that says "no reason typed" is not a reason', () => {
  assert.equal(needs('PUT', '/admin/money/settings', { feePercent: 3, reason: 'Festival offer' }).why, false); assert.equal(needs('PUT', '/admin/money/settings?why=Festival', {}).why, false);
  assert.equal(hasWhy('/admin/x?why=', {}), false); assert.equal(hasWhy('/admin/x', { reason: 'Changed in the admin, no reason typed: Turn OFF: Games' }), false);
  assert.deepEqual(withReason({ on: true, reason: 'Changed in the admin, no reason typed: x' }, 'Asked by the owner'), { on: true, reason: 'Asked by the owner' });
  assert.deepEqual(withReason({ reason: 'mine' }, 'other'), { reason: 'mine' });
});

test('a high-impact switch is asked about from every page, on or off, and a normal one is not', () => {
  assert.deepEqual(needs('PUT', '/admin/features/center/payments/switch', { on: false, reason: 'Changed in the admin, no reason typed: x' }, {}, sens), { why: true, high: ['payments'], word: 'OFF' });
  assert.deepEqual(needs('PUT', '/admin/turn-on/privateChats', undefined, {}, sens), { why: true, high: ['privateChats'], word: 'ON' });
  assert.deepEqual(needs('PUT', '/admin/turn-on/games', undefined, {}, sens), { why: false, high: [], word: 'ON' });
  assert.deepEqual(needs('PUT', '/admin/money/live', { on: true }), { why: true, high: ['Real payments'], word: 'ON' });
  const base = { features: { payments: false, games: false } };
  assert.deepEqual(needs('PUT', '/admin/config/base', { features: { payments: true, games: true } }, { base }, sens), { why: true, high: ['payments'], word: 'SAVE' });
  assert.deepEqual(needs('PUT', '/admin/config/base', { features: { payments: false, games: true } }, { base }, sens), { why: false, high: [], word: 'SAVE' });
  assert.equal(asksRegistry('PUT', '/admin/config/base?was=1'), true); assert.equal(asksRegistry('GET', '/admin/config/base'), false); assert.equal(asksRegistry('PUT', '/admin/company'), false);
});

test('the question says what was and what will be: only what is sent, money in rupees', () => {
  assert.deepEqual(changesOf({ minPaise: 10000, feePercent: 5, other: 1 }, { minPaise: 1234500, feePercent: 7 }).map(c => `${c.path}: ${c.a} → ${c.b}`), ['Fee percent: 5 → 7', 'Min: ₹100 → ₹12,345']);
  assert.deepEqual(changesOf(null, { a: 1 }), []); assert.deepEqual(changesOf({ a: 1 }, [1]), []);
});

test('every page that saves money, keys or rights goes through this door: api() is the only way out, and only two editors ask by themselves', () => {
  const dir = new URL('../src/', import.meta.url), files = [...readdirSync(dir).filter(f => /\.tsx?$/.test(f)), ...readdirSync(new URL('pages/', dir)).filter(f => /\.tsx?$/.test(f)).map(f => 'pages/' + f)];
  const own: string[] = [], direct: string[] = [];
  for (const f of files) { const t = readFileSync(new URL(f, dir), 'utf8'); if (f !== 'api.ts' && /asked: true/.test(t)) own.push(f); if (f !== 'api.ts' && /fetch\([^)]*\/admin\/[^)]*method: '(PUT|PATCH|DELETE)'/.test(t)) direct.push(f); }
  assert.deepEqual(own.sort(), ['App.tsx', 'pages/SwitchDesk.tsx']); assert.deepEqual(direct, []);
  assert.match(readFileSync(new URL('App.tsx', dir), 'utf8'), /<AskWindow \/><WhyDoor \/>/);
  assert.match(readFileSync(new URL('WhyDoor.tsx', dir), 'utf8'), /return await \(master \? typed\(line, n\.word\) : sure\(line\)\)/);      // one window, never two; real money for everyone keeps its word
});
