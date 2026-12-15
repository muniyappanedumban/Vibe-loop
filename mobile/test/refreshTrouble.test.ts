// A busy or broken server must never sign people out (vibeloop3, HIGH). The real renewal code of api.ts is run here against a fake server.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { deletingAt, gateAfterRefresh, refreshPause, refreshRefused, singleFlight, switchedSince } from '../src/lib/tokenRefresh.ts';
import { transpileModule, ModuleKind, ScriptTarget } from 'typescript';

function phone(answer: () => { status: number; body?: any; headers?: Record<string, string> }) {
  const src = readFileSync('src/lib/api.ts', 'utf8'); const from = src.indexOf('const notBefore = new Map'), to = src.indexOf('/** The new access token, or null'); assert.ok(from > 0 && to > from);
  const js = transpileModule(src.slice(from, to).replace('export const refreshOutcome', 'const refreshOutcome') + '\nreturn refreshOutcome;', { compilerOptions: { module: ModuleKind.None, target: ScriptTarget.ES2022 } }).outputText;
  const store: Record<string, string> = { A: 'old', 'rt.A': 'r1' }; let asked = 0, forgotten = 0; const told: unknown[] = []; const state: any = { apiUrl: 'x', activeId: 'A', token: 'old' }; const clock = { now: 1_000_000 };
  const fetch = async () => { asked++; const a = answer(); return { status: a.status, ok: a.status >= 200 && a.status < 300, headers: { get: (h: string) => a.headers?.[h] ?? null }, json: async () => a.body ?? {} }; };
  const refresh = new Function('singleFlight', 'useSession', 'secure', 'fetch', 'APP_VERSION', 'forgetAccount', 'switchedSince', 'refreshPause', 'refreshRefused', 'deletingAt', 'deletingHooks', 'Date', js)(singleFlight, { getState: () => state, setState: (p: any) => Object.assign(state, p) },
    { get: async (k: string) => store[k], set: async (k: string, v: string) => { store[k] = v; } }, fetch, '1', async () => { forgotten++; }, switchedSince, refreshPause, refreshRefused, deletingAt, [() => { throw new Error('one broken listener'); }, (id: string, at: number) => { told.push([id, at, forgotten]); }], { now: () => clock.now });
  return { refresh, store, clock, told, get asked() { return asked; }, get forgotten() { return forgotten; } };
}
test('429, 5xx, a 400 or 403 from something in front of the server, and an OK answer without a token: nobody is signed out, and the next try works', async () => {
  for (const status of [429, 500, 502, 503, 400, 403, 401, 200]) {   // 401 without our code: a proxy or captive portal
    let ok = false; const p = phone(() => (ok ? { status: 200, body: { token: 'new', refreshToken: 'r2' } } : { status })); const o = await p.refresh();
    assert.deepEqual(o, { why: 'offline' }, String(status)); assert.equal(p.forgotten, 0); assert.equal(p.store['rt.A'], 'r1'); assert.equal(gateAfterRefresh(o, 'A', 'A'), false);
    assert.deepEqual(await p.refresh(), { why: 'offline' }); assert.equal(p.asked, 1, 'a pause: the server is not asked again at once');
    ok = true; p.clock.now += 61_000; assert.deepEqual(await p.refresh(), { token: 'new' }); assert.equal(p.store['rt.A'], 'r2');
  }
});
test('our server\'s 401 and a 422 are a refusal: signed out', async () => { for (const [status, body] of [[401, { detail: 'x', code: 'session_ended' }], [401, { detail: 'Session ended — sign in again' }], [422, {}]] as const) { const p = phone(() => ({ status, body })); assert.deepEqual(await p.refresh(), { why: 'refused' }); assert.equal(p.forgotten, 1); } });
test('an account set to be deleted elsewhere: what is kept only on this phone hears the date before the sign-out; a plain refusal says nothing', async () => {
  const p = phone(() => ({ status: 401, body: { code: 'session_ended', account: 'deleting', deleteAt: 77 } })); assert.deepEqual(await p.refresh(), { why: 'refused' }); assert.deepEqual(p.told, [['A', 77, 0]]); assert.equal(p.forgotten, 1);
  for (const body of [{ code: 'session_ended' }, { account: 'deleting', deleteAt: 77 }, { code: 'session_ended', account: 'deleting', deleteAt: 0 }, null]) assert.equal(deletingAt(body), null);
});
test('an older server without renewal (404) stays as it was', async () => { const p = phone(() => ({ status: 404 })); assert.deepEqual(await p.refresh(), { why: 'none' }); assert.equal(p.forgotten, 0); });
test('the pause: what a 429 asks, within 5 minutes; after anything else short enough for the server to take the old code again', () => {
  assert.equal(refreshPause(429, '120'), 120_000); assert.equal(refreshPause(429, '900'), 300_000); assert.equal(refreshPause(429, null), 60_000); assert.ok(refreshPause(502, '900') + 20_000 < 30_000);
});
test('a call that cannot renew counts as no connection, so the outbox keeps its messages', () => assert.match(readFileSync('src/lib/api.ts', 'utf8'), /o\.why === 'offline'\) throw new ApiError\(0,/));
