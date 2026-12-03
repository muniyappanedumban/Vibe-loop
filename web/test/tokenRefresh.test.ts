import { test } from 'node:test';
import assert from 'node:assert/strict';
import { after401, makeRefresher, sendFresh, shouldRefresh, type RefreshDeps } from '../src/tokenRefresh.ts';

function world(answer: () => Promise<{ status: number; data: unknown }>) {
  const s = { token: 'old' as string | null, rt: 'rt-1' as string | null, posts: 0, signOuts: 0, saved: [] as string[], elsewhere: [] as [string, string, string | null][] };
  const d: RefreshDeps = {
    getToken: () => s.token, getRefresh: () => s.rt,
    post: async rt => { s.posts++; assert.equal(rt, 'rt-1'); await new Promise(r => setTimeout(r, 10)); return answer(); },
    save: (t, rt) => { s.token = t; s.rt = rt; s.saved.push(t); },
    saveFor: (was, t, rt) => { s.elsewhere.push([was, t, rt]); },
    signOut: () => { s.signOuts++; s.token = null; s.rt = null; },
  };
  return { s, d, refresh: makeRefresher(d) };
}

test('which 401s are an expired token', () => {
  assert.equal(shouldRefresh(401, true, false, undefined, '/business/campaigns'), true);
  assert.equal(shouldRefresh(401, true, true, undefined, '/business/campaigns'), false);         // retried once already
  assert.equal(shouldRefresh(401, true, false, 'step_up_required', '/business/billing'), false); // the step-up sheet answers it
  for (const p of ['/auth/login', '/auth/refresh', '/otp/verify', '/login']) assert.equal(shouldRefresh(401, true, false, undefined, p), false);
  assert.equal(shouldRefresh(401, true, false, undefined, '/auth/logout-all'), true);            // "Sign out everywhere": else only this tab is signed out
  assert.equal(shouldRefresh(401, true, false, undefined, '/auth/logout'), true);                // a normal sign-out ends the session on the server too
  assert.equal(shouldRefresh(401, false, false, undefined, '/me'), false);
  assert.equal(shouldRefresh(403, true, false, undefined, '/me'), false);
});

test('concurrent 401s share one refresh and all retry with the new token', async () => {
  const { s, d, refresh } = world(async () => ({ status: 200, data: { token: 'new', refreshToken: 'rt-2' } }));
  const out = await Promise.all([1, 2, 3].map(() => after401(d, refresh, 'old', false, undefined, '/business/campaigns')));
  assert.equal(s.posts, 1);
  assert.deepEqual(out, [{ retryWith: 'new' }, { retryWith: 'new' }, { retryWith: 'new' }]);
  assert.equal(s.token, 'new'); assert.equal(s.rt, 'rt-2'); assert.equal(s.signOuts, 0);
});

test('a refused refresh signs out once, with no loop', async () => {
  const { s, d, refresh } = world(async () => ({ status: 401, data: { detail: 'Session ended' } }));
  const out = await Promise.all([1, 2, 3].map(() => after401(d, refresh, 'old', false, undefined, '/me')));
  assert.equal(s.posts, 1); assert.equal(s.signOuts, 1);
  assert.deepEqual(out.filter(o => 'signedOut' in o && o.signedOut).length, 1);
  assert.equal(await refresh(), null); assert.equal(s.posts, 1);      // signed out: nothing is offered again
});

test('a retried call that is refused again signs out without another refresh', async () => {
  const { s, d, refresh } = world(async () => ({ status: 200, data: { token: 'new', refreshToken: 'rt-2' } }));
  s.token = 'new';
  assert.deepEqual(await after401(d, refresh, 'new', true, undefined, '/me'), { signedOut: true });
  assert.equal(s.posts, 0); assert.equal(s.signOuts, 1);
});

test('no stored refresh token: sign out as before, once', async () => {
  const a = world(async () => ({ status: 200, data: {} })); a.s.rt = null;
  assert.deepEqual(await after401(a.d, a.refresh, 'old', false, undefined, '/me'), { signedOut: true }); assert.equal(a.s.posts, 0);
});

test('the server cannot be reached, fails or is busy: still signed in, the refresh token kept (vibeloop5 L1)', async () => {
  for (const answer of [async () => { throw new Error('offline'); }, async () => ({ status: 503, data: null }), async () => ({ status: 429, data: { detail: 'Too many attempts' } })]) {
    const b = world(answer as () => Promise<{ status: number; data: unknown }>);
    assert.deepEqual(await after401(b.d, b.refresh, 'old', false, undefined, '/me'), { offline: true });
    assert.equal(b.s.signOuts, 0); assert.equal(b.s.token, 'old'); assert.equal(b.s.rt, 'rt-1');
  }
});

test('a 401 that arrives after another call already refreshed retries with that token, without a second rotation (vibeloop5 L2)', async () => {
  const { s, d, refresh } = world(async () => ({ status: 200, data: { token: 'new', refreshToken: 'rt-2' } }));
  assert.deepEqual(await after401(d, refresh, 'old', false, undefined, '/me'), { retryWith: 'new' });
  assert.deepEqual(await after401(d, refresh, 'old', false, undefined, '/business/campaigns'), { retryWith: 'new' });      // late, same old token
  assert.equal(s.posts, 1);
});

test('an answer that arrives after switching to another account changes nothing', async () => {
  const { s, d, refresh } = world(async () => ({ status: 200, data: { token: 'new', refreshToken: 'rt-2' } }));
  const p = after401(d, refresh, 'old', false, undefined, '/me'); s.token = 'other';      // switched account while refreshing
  assert.deepEqual(await p, { signedOut: false });      // the refresh answer is dropped; 'other' is not touched
  assert.equal(s.token, 'other'); assert.deepEqual(s.saved, []); assert.equal(s.signOuts, 0);
  assert.deepEqual(s.elsewhere, [['old', 'new', 'rt-2']]);      // the old account's saved copy follows the rotation (vibeloop4 M1): no spent token offered later
});

test('an upload or download with an expired token is sent again once with the new one', async () => {
  const { s, d, refresh } = world(async () => ({ status: 200, data: { token: 'new', refreshToken: 'rt-2' } }));
  const sent: string[] = []; const call = async (t: string) => { sent.push(t); return new Response('{}', { status: t === 'new' ? 200 : 401 }); };
  assert.equal((await sendFresh(d, refresh, '/media', call)).status, 200);
  assert.deepEqual(sent, ['old', 'new']); assert.equal(s.signOuts, 0);
});
test('a question to confirm is not an expired token; no internet signs nobody out', async () => {
  const { s, d, refresh } = world(async () => { throw new Error('no internet'); });
  const no = async () => new Response('{"detail":{"code":"step_up_required"}}', { status: 401 });
  const r = await sendFresh(d, refresh, '/business/x.csv', no, x => (x as { detail: { code: string } }).detail.code === 'step_up_required');
  assert.equal(r.status, 401); assert.equal((await r.json()).detail.code, 'step_up_required'); assert.equal(s.posts, 0);
  await assert.rejects(sendFresh(d, refresh, '/media', no)); assert.equal(s.signOuts, 0);
});
