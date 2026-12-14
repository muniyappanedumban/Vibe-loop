// Security O1: before the access token drops to 60 min, prove an expired token refreshes silently:
// one refresh for many concurrent 401s, the request is retried once, and no sign-out unless the refresh itself fails.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { shouldRefresh, singleFlight } from '../src/lib/tokenRefresh.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran

test('only an expired-token 401 on a signed-in, not-yet-retried, non-auth call refreshes', () => {
  assert.equal(shouldRefresh(401, true, false, undefined, '/feed'), true);
  assert.equal(shouldRefresh(401, true, true, undefined, '/feed'), false);              // retried once already → no loop
  assert.equal(shouldRefresh(401, false, false, undefined, '/feed'), false);            // signed out
  assert.equal(shouldRefresh(401, true, false, 'step_up_required', '/feed'), false);    // step-up has its own flow
  for (const p of ['/auth/refresh', '/login', '/otp/verify']) assert.equal(shouldRefresh(401, true, false, undefined, p), false);
  for (const p of ['/auth/logout', '/auth/logout-all']) { assert.equal(shouldRefresh(401, true, false, undefined, p), true); assert.equal(shouldRefresh(401, true, true, undefined, p), false); }   // or the other devices stay signed in
  assert.equal(shouldRefresh(403, true, false, undefined, '/feed'), false);
});

// A small model of api.call() built from the same helpers, against a fake server whose first token has expired.
function world(refreshOk = true) {
  let token = 'old'; let refreshCalls = 0; let signedOut = 0; const seen: string[] = [];
  const refresh = singleFlight(async () => { refreshCalls++; await new Promise(r => setTimeout(r, 15)); if (!refreshOk) return null; token = 'new'; return token; });
  const server = async (t: string) => { seen.push(t); return t === 'new' ? 200 : 401; };
  async function call(path: string, retried = false): Promise<number> {
    const status = await server(token);
    if (shouldRefresh(status, true, retried, undefined, path)) { const f = await refresh(); if (f) return call(path, true); signedOut++; }
    return status;
  }
  return { call, get refreshCalls() { return refreshCalls; }, get signedOut() { return signedOut; }, seen };
}

test('expired access token: ONE refresh for 5 concurrent calls, each retried once, all succeed, no sign-out', async () => {
  const w = world();
  const res = await Promise.all(['/a', '/b', '/c', '/d', '/e'].map(p => w.call(p)));
  assert.deepEqual(res, [200, 200, 200, 200, 200]);
  assert.equal(w.refreshCalls, 1); assert.equal(w.signedOut, 0);
  assert.equal(w.seen.filter(t => t === 'old').length, 5); assert.equal(w.seen.filter(t => t === 'new').length, 5);
});

test('refresh refused: signed out once per call, no retry loop, still one refresh request', async () => {
  const w = world(false);
  const res = await Promise.all(['/a', '/b'].map(p => w.call(p)));
  assert.deepEqual(res, [401, 401]); assert.equal(w.refreshCalls, 1); assert.equal(w.signedOut, 2); assert.equal(w.seen.length, 2);
});

test('a later expiry refreshes again (single-flight resets after it settles)', async () => {
  let n = 0; const f = singleFlight(async () => ++n);
  assert.equal(await f(), 1); assert.equal(await f(), 2);
});

test('api.ts uses these helpers and only shows "signed out" after the refresh failed or on the retried call', () => {
  const s = __RFS('src/lib/api.ts', 'utf8');
  assert.match(s, /export const refreshOutcome = singleFlight\(/);
  assert.match(s, /if \(shouldRefresh\(r\.status, !!token, retried, data\?\.detail\?\.code, path\)\) \{\n\s+const o = await refreshOutcome\(\); if \('token' in o\) return call<T>\(method, path, body, timeoutMs, stepUp, true, extra\);\n\s+if \(gateAfterRefresh\(o, callerId, useSession\.getState\(\)\.activeId\)\) useGate\.setState\(\{ kind: 'session'/);
  assert.match(s, /!\/\^\\\/\(auth\|login\|otp\)\/\.test\(path\) && retried\) useGate/);
});

test('vibeloop3 M1: a refresh answer that lands after an account switch changes nothing for the new account and shows no gate', async () => {
  const { switchedSince } = await import('../src/lib/tokenRefresh.ts');
  const session = { activeId: 'A', token: 'A-old' as string }; const store: Record<string, string> = {}; let gate = 0;
  let release!: () => void; const wait = new Promise<void>(r => { release = r; });
  const refresh = singleFlight(async () => { const id = session.activeId; await wait; store[id] = 'A-new';
    if (switchedSince(id, session.activeId)) return null; session.token = 'A-new'; return 'A-new'; });
  const call = async () => { const callerId = session.activeId; const f = await refresh(); if (!f && !switchedSince(callerId, session.activeId)) gate++; return f; };
  const p = call(); session.activeId = 'B'; session.token = 'B-tok'; release(); assert.equal(await p, null);
  assert.equal(session.token, 'B-tok'); assert.equal(gate, 0); assert.equal(store.A, 'A-new');   // the old account still got its new pair
  const s = __RFS('src/lib/api.ts', 'utf8');
  assert.match(s, /if \(switchedSince\(activeId, useSession\.getState\(\)\.activeId\)\) return \{ why: 'switched' \};[^\n]*\n\s+useSession\.setState\(\{ token: d\.token \}\)/);
  assert.match(s, /if \(gateAfterRefresh\(o, callerId, useSession\.getState\(\)\.activeId\)\) useGate\.setState\(\{ kind: 'session'/);
});

test('gate after a token-less refresh: refused → signed out (even though the account is now gone); offline or switched → no gate', async () => {
  const { gateAfterRefresh } = await import('../src/lib/tokenRefresh.ts');
  assert.equal(gateAfterRefresh({ why: 'refused' }, 'A', null), true);     // forgetAccount cleared activeId: still tell them
  assert.equal(gateAfterRefresh({ why: 'offline' }, 'A', 'A'), false);     // a network blip never signs anyone out
  assert.equal(gateAfterRefresh({ why: 'switched' }, 'A', 'B'), false);
  assert.equal(gateAfterRefresh({ why: 'none' }, 'A', 'A'), true);         // no refresh token / old server: the 401 stands
  assert.equal(gateAfterRefresh({ why: 'none' }, 'A', 'B'), false);
  const s = __RFS('src/lib/api.ts', 'utf8');
  assert.match(s, /await forgetAccount\(activeId\); return \{ why: 'refused' \}/); assert.match(s, /catch \{ return \{ why: 'offline' \}; \}/);
});

test('signing out of A while somebody switches to B forgets A and leaves B alone', async () => {
  const s = __RFS('src/lib/sync.ts', 'utf8'); const fn = (n: string) => { const a = s.slice(s.indexOf(`async function ${n}(`)); return a.slice(0, a.search(/\n(\/\*\*|export|\n)/)).replace('id: string | null', 'id'); };
  for (const [name, path] of [['signOut', '/auth/logout'], ['signOutEverywhere', '/auth/logout-all']]) for (const moves of [true, false]) {
    const st: any = { activeId: 'A', accounts: [{ id: 'A' }, { id: 'B' }] }; const did: string[] = [];
    const make = new Function('useSession', 'call', 'forgetAccount', 'useGate', 'useStore', 'useSocial', 'switchAccount', 'dropPhoneKey', `${fn(name)}\n${fn('leave')}\nreturn ${name};`);
    await make({ getState: () => st }, async (_m: string, p: string) => { assert.equal(p, path); if (moves) st.activeId = 'B'; },
      async (id: string) => { did.push('forget ' + id); st.accounts = st.accounts.filter((a: any) => a.id !== id); if (st.activeId === id) st.activeId = null; },
      { getState: () => ({ kind: null }) }, { getState: () => ({ reset: () => did.push('reset') }) }, { setState: () => {}, getInitialState: () => ({}) }, async (id: string) => { did.push('to ' + id); }, async (id: string) => assert.equal(id, 'A'))();
    assert.deepEqual(did, moves ? ['forget A'] : ['forget A', 'reset', 'to B'], name);
  }
});
