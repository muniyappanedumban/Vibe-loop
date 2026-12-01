// Security O1: before the access token drops to 60 min, prove an expired token refreshes silently:
// one refresh for many concurrent 401s, the request is retried once, and no sign-out unless the refresh itself fails.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { shouldRefresh, singleFlight } from '../src/lib/tokenRefresh.ts';

test('only an expired-token 401 on a signed-in, not-yet-retried, non-auth call refreshes', () => {
  assert.equal(shouldRefresh(401, true, false, undefined, '/feed'), true);
  assert.equal(shouldRefresh(401, true, true, undefined, '/feed'), false);              // retried once already → no loop
  assert.equal(shouldRefresh(401, false, false, undefined, '/feed'), false);            // signed out
  assert.equal(shouldRefresh(401, true, false, 'step_up_required', '/feed'), false);    // step-up has its own flow
  for (const p of ['/auth/refresh', '/login', '/otp/verify']) assert.equal(shouldRefresh(401, true, false, undefined, p), false);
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
  const s = readFileSync('src/lib/api.ts', 'utf8');
  assert.match(s, /export const refreshAccess = singleFlight\(/);
  assert.match(s, /if \(shouldRefresh\(r\.status, !!token, retried, data\?\.detail\?\.code, path\)\) \{\n\s+const fresh = await refreshAccess\(\); if \(fresh\) return call<T>\(method, path, body, timeoutMs, stepUp, true\);\n\s+useGate\.setState\(\{ kind: 'session'/);
  assert.match(s, /!\/\^\\\/\(auth\|login\|otp\)\/\.test\(path\) && retried\) useGate/);
});
