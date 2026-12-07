// A change or confirmation of the email ends the old session: the new one belongs to the account that asked (vibeloop5's reading).
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { keepRenewed, renewsSession } from '../src/lib/tokenRefresh.ts';

const phone = (accounts: string[], active: string | null) => { const kept: Record<string, string> = {}; const w = { active, token: 'old-' + active, kept, accounts };
  return { w, d: { has: (id: string) => w.accounts.includes(id), active: () => w.active, set: async (id: string, v: string) => { kept[id] = v; }, use: (t: string) => { w.token = t; } } }; };
const answer = { token: 'new-A', refreshToken: 'rt-A' };

test('still the same account: kept and used', async () => {
  const { w, d } = phone(['A', 'B'], 'A'); await keepRenewed(d, 'A', answer);
  assert.deepEqual(w.kept, { A: 'new-A', 'rt.A': 'rt-A' }); assert.equal(w.token, 'new-A');
});
test('switched to B while waiting: kept for A, B keeps its own and stays on screen', async () => {
  const { w, d } = phone(['A', 'B'], 'A'); w.active = 'B'; w.token = 'old-B'; await keepRenewed(d, 'A', answer);
  assert.deepEqual(w.kept, { A: 'new-A', 'rt.A': 'rt-A' }); assert.equal(w.token, 'old-B'); assert.equal(w.active, 'B');
});
test('switched while the phone was storing it: B is still untouched', async () => {
  const { w, d } = phone(['A', 'B'], 'A'); const set = d.set; d.set = async (id, v) => { w.active = 'B'; w.token = 'old-B'; await set(id, v); };
  await keepRenewed(d, 'A', answer); assert.equal(w.token, 'old-B'); assert.equal(w.active, 'B');
});
test('removed from this phone meanwhile, or no token in the answer: nothing is stored', async () => {
  const { w, d } = phone(['B'], 'B'); await keepRenewed(d, 'A', answer); await keepRenewed(d, 'B', {}); assert.deepEqual(w.kept, {}); assert.equal(w.token, 'old-B');
});
test('only these two answers', () => {
  assert.ok(renewsSession('POST', '/me/email/own/confirm') && renewsSession('POST', '/me/email/change/confirm'));
  for (const p of ['/login', '/otp/verify', '/me/email/own/start']) assert.equal(renewsSession('POST', p), false);
});
