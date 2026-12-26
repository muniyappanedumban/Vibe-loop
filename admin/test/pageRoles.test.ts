// A page is in a role's menu only if the role may read what the page is about; the home page works for every role.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const app = readFileSync('src/App.tsx', 'utf8');
const at = app.indexOf('const PAGE_PERM'), perm = app.slice(at, app.indexOf('\n};', at) + 1);
const fn = (n: string) => { const i = app.indexOf(`function ${n}(`); return app.slice(i, app.indexOf('\n}', i)); };

test('the menu asks for the permission the server asks for', () => {
  for (const [k, v] of Object.entries({ payouts: 'payouts.read', refunds: 'refunds.read', abuse: 'moderation.read', reviews: 'moderation.read', catalog10k: 'config.read', websites: 'config.read' })) assert.ok(perm.includes(`\n  ${k}: '${v}',`), k);
});
test('Mission Control waits only for what the role may read', () => {
  const d = fn('Dashboard');
  for (const p of ['config.read', 'audit.read', 'analytics.read']) assert.match(d, new RegExp(`may\\('${p.replace('.', '\\.')}'\\) \\? `));
  assert.doesNotMatch(d, /rs=\{\[ov, kill, audit\]\}/);
});
test('Money, Promos and Boosts open without settings access', () => { for (const n of ['MoneyPage', 'PromosPage', 'BoostsPage']) assert.match(fn(n), /\('config\.read'\)/, n); });
