// Security O1 (admin): an expired staff token refreshes silently instead of signing the admin out every hour.
// One refresh for many concurrent 401s, each request retried once, no sign-out unless the refresh fails, and a staff
// tab idle for 30 min is signed out instead of being kept alive by background polling.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { shouldRefresh, singleFlight, mayRefresh, STAFF_IDLE_MS, sameSignIn, refreshRefused } from '../src/tokenRefresh.ts';

test('only an expired-token 401 on a signed-in, not-yet-retried, non-auth call refreshes', () => {
  assert.equal(shouldRefresh(401, true, false, undefined, '/admin/overview'), true);
  assert.equal(shouldRefresh(401, true, true, undefined, '/admin/overview'), false);             // retried once already: no loop
  assert.equal(shouldRefresh(401, false, false, undefined, '/admin/overview'), false);           // signed out
  assert.equal(shouldRefresh(401, true, false, 'step_up_required', '/admin/roles'), false);      // step-up has its own sheet
  assert.equal(shouldRefresh(401, true, false, 'step_up_wrong', '/admin/roles'), false);         // wrong password in the sheet
  for (const p of ['/auth/refresh', '/auth/login', '/login', '/otp/verify', '/me/step-up']) assert.equal(shouldRefresh(401, true, false, undefined, p), false);
  assert.equal(shouldRefresh(403, true, false, undefined, '/admin/overview'), false);
});

test('staff idle limit is 30 minutes', () => {
  assert.equal(STAFF_IDLE_MS, 30 * 60 * 1000);
  assert.equal(mayRefresh(0, STAFF_IDLE_MS - 1), true);
  assert.equal(mayRefresh(0, STAFF_IDLE_MS), false);
});

// A model of api() built from the same helpers, against a fake server whose first token has expired.
function world(refreshOk = true, idle = false) {
  let token = 'old'; let refreshCalls = 0; let signedOut = 0; const seen: string[] = [];
  const last = idle ? 0 : Date.now();
  const refresh = singleFlight(async () => { refreshCalls++; await new Promise(r => setTimeout(r, 15)); if (!refreshOk || !mayRefresh(last, idle ? STAFF_IDLE_MS : Date.now())) return null; token = 'new'; return token; });
  const server = async (t: string) => { seen.push(t); return t === 'new' ? 200 : 401; };
  async function call(path: string, retried = false): Promise<number> {
    const tok = token; const st = await server(tok);
    if (shouldRefresh(st, true, retried, undefined, path)) { if (await refresh()) return call(path, true); }
    if (st === 401) signedOut++;
    return st;
  }
  return { call, stats: () => ({ refreshCalls, signedOut, seen }) };
}

test('five requests that all find the token expired share one refresh and all succeed', async () => {
  const w = world();
  const r = await Promise.all(['/a', '/b', '/c', '/d', '/e'].map(p => w.call(p)));
  assert.deepEqual(r, [200, 200, 200, 200, 200]);
  assert.equal(w.stats().refreshCalls, 1); assert.equal(w.stats().signedOut, 0);
});

test('a refused refresh signs out once per request and never loops', async () => {
  const w = world(false);
  assert.deepEqual(await Promise.all([w.call('/a'), w.call('/b')]), [401, 401]);
  assert.equal(w.stats().refreshCalls, 1); assert.equal(w.stats().signedOut, 2);
});

test('an idle staff tab is signed out instead of refreshed', async () => {
  const w = world(true, true);
  assert.equal(await w.call('/admin/overview'), 401); assert.equal(w.stats().signedOut, 1);
});

test('api.ts uses these helpers, stores the rotating refresh token and clears it on sign-out', () => {
  const src = readFileSync(new URL('../src/api.ts', import.meta.url), 'utf8');
  assert.match(src, /import \{ shouldRefresh, singleFlight, mayRefresh, sameSignIn, refreshRefused \} from '\.\/tokenRefresh'/);
  assert.match(src, /const refreshOnce = singleFlight\(/);
  assert.match(src, /const t = await refreshOnce\(\);/);
  assert.match(src, /if \(t === OFFLINE\) throw new ApiError\(/);                 // a network blip during refresh keeps the session
  assert.match(src, /catch \{ return OFFLINE; \}/);

  assert.match(src, /sessionStorage\.removeItem\(RKEY\)/);
  assert.equal((src.match(/setSession\(r\.token!?, r\.user!?, r\.refreshToken\)/g) ?? []).length, 3);   // password, code and second-step sign-ins
  assert.doesNotMatch(src, /localStorage/);   // tab-only, like the access token
});

test('F2: a late 401 is retried only with a token of the SAME sign-in, never with another staff member\'s', () => {
  const rotated = new Map<string, string>([['a1', 'a2'], ['a2', 'a3']]);
  assert.equal(sameSignIn(rotated, 'a1', 'a3'), true);     // two silent refreshes later: still staff A
  assert.equal(sameSignIn(rotated, 'a1', 'b1'), false);    // signed out, then staff B signed in: never retried as B
  assert.equal(sameSignIn(new Map(), 'a1', 'b1'), false);  // sign-in clears the chain
  assert.equal(sameSignIn(rotated, 'a1', null), false);
  assert.equal(sameSignIn(new Map([['x', 'y'], ['y', 'x']]), 'x', 'z'), false);   // no loop on a cycle
});

test('F3: only a refusal from /auth/refresh signs out; a server error keeps the session', () => {
  for (const s of [400, 401, 403, 404]) assert.equal(refreshRefused(s), true);
  for (const s of [429, 500, 502, 503, 504]) assert.equal(refreshRefused(s), false);
});

test('api.ts: the late-401 reuse is reachable, guarded by sameSignIn, and the chain resets on every sign-in or sign-out', () => {
  const src = readFileSync(new URL('../src/api.ts', import.meta.url), 'utf8');
  assert.match(src, /if \(sameSignIn\(rotated, tok, cur\)\) return send<T>\(path, opts, stepUp, true\)/);
  assert.doesNotMatch(src, /shouldRefresh\([^\n]*\) && getToken\(\) === tok\)/);    // F1: the outer guard that made it dead code
  assert.match(src, /rotated\.clear\(\)/);
  assert.match(src, /if \(!res\.ok\) return refreshRefused\(res\.status\) \? null : OFFLINE/);
});
