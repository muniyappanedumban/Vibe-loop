import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { payShown, payShownAny, PAY_KINDS } from '../src/lib/payKinds.ts';
test('a kind of payment is hidden unless the server lists it for this person', () => {
  for (const cfg of [null, undefined, {}, { pay: null }, { pay: {} }, { pay: { shown: true } }, { pay: { shown: 'tip' } }, { pay: { shown: [] } }, { features: { money: true, subscriptions: true } }]) for (const k of PAY_KINDS) assert.equal(payShown(cfg, k), false);
  const cfg = { pay: { shown: ['tip'] } };
  assert.equal(payShown(cfg, 'tip'), true); assert.equal(payShown(cfg, 'gift'), false); assert.equal(payShownAny(cfg, ['gift', 'tip']), true); assert.equal(payShownAny(cfg, []), false);
});
test('every order kind the server makes has its name here', () => {
  const dir = '../backend/app/', made = new Set<string>();
  for (const f of readdirSync(dir).filter(x => x.endsWith('.py'))) { const s = readFileSync(dir + f, 'utf8'); if (!s.includes('create_order(')) continue;
    for (const m of s.matchAll(/create_order\([^\n]*?kind="([a-z_]+)"/g)) made.add(m[1]);
    if (/create_order\([^\n]*kind=(FEE_)?KIND/.test(s)) { const k = s.match(/^(?:FEE_)?KIND = "([a-z_]+)"/m); if (k) made.add(k[1]); } }
  assert.ok(made.size > 15); assert.deepEqual([...made].filter(k => !(PAY_KINDS as readonly string[]).includes(k)), []);
});
