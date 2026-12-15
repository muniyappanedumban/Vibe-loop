import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { LIMITS, KINDS, evidence, fits, kept, shown } from '../src/riskFlags.ts';
import { toForm, toRules } from '../src/helpRules.ts';

test('every staff role the server knows can sign in to the panel', () => {
  const py = readFileSync(new URL('../../backend/app/perms.py', import.meta.url), 'utf8'); const names = (s: string) => [...s.matchAll(/"([a-z_]+)"/g)].map(m => m[1]);
  const server = [...names(/^STAFF_ROLES = \((.*?)\)/m.exec(py)![1]), ...names(/^NEW_ROLES = \(([\s\S]*?)\)/m.exec(py)![1])];
  const panel = [...readFileSync(new URL('../src/api.ts', import.meta.url), 'utf8').match(/export const STAFF = \[(.*?)\]/)![1].matchAll(/'([a-z_]+)'/g)].map(m => m[1]);
  assert.ok(server.includes('custom')); assert.deepEqual([...panel].sort(), [...server].sort());
});

test('fraud limits: every server limit has a row; rupees and per cent come back as they were', () => {
  const py = readFileSync(new URL('../../backend/app/routes_risk.py', import.meta.url), 'utf8');
  const keys = [...py.slice(py.indexOf('DEFAULTS = {'), py.indexOf('class RiskFlag')).matchAll(/"(\w+)": /g)].map(m => m[1]).filter(k => !['enabled', 'autoHoldOnHigh', 'adClickCheck', 'couponCheck', 'failedCheck'].includes(k));
  assert.deepEqual(LIMITS.map(l => l[0]).sort(), keys.sort());
  for (const [v, u] of [[2000000, 'rs'], [0.3, 'pct'], [0.6, 'pct'], [10, 'n']] as const) assert.equal(kept(shown(v, u), u), v);
  assert.equal(evidence({ spend24h: 2000000 }), '₹20,000 spent in 24 hours');
});

test('fraud flags: every check has its words, and a flag offers only what fits it', () => {
  const py = readFileSync(new URL('../../backend/app/routes_risk.py', import.meta.url), 'utf8');
  for (const [, k] of py.matchAll(/flag\(db, "([a-z_]+)"/g)) assert.ok(KINDS[k], k);
  const all = ['finance.write', 'users.write'], ad = { subjectType: 'campaign', evidence: {} }, post = { subjectType: 'post', evidence: { authorId: 'u1' } }, u = { subjectType: 'user', evidence: {} };
  assert.ok(fits(ad, 'confirm', all)); assert.ok(!fits(ad, 'hold', all)); assert.ok(fits(post, 'suspend', all)); assert.ok(!fits(u, 'suspend', ['finance.write'])); assert.ok(fits(u, 'hold', ['finance.write']));
});

test('help rules: form and back; empty means everyone', () => {
  const r = { platforms: ['ios'], langs: ['ta', 'hi'], minAppVersion: '1.2', startAt: 1_800_000_000_000 - 1_800_000_000_000 % 60000, fallback: 'help-all' };
  const b = toRules(toForm(r)); assert.deepEqual(b.langs, r.langs); assert.equal(b.startAt, r.startAt); assert.equal(b.fallback, 'help-all');
  assert.deepEqual(Object.values(toRules(toForm({}))).filter(x => x !== null && (x as unknown[]).length), []);
});
