// Silent access-token refresh rules (security O1: the access token may drop to 60 min). Pure, so node:test covers it.
// - shouldRefresh: which 401s are an expired access token (not a step-up, not the sign-in endpoints, not an already-retried call).
// - singleFlight: concurrent 401s share ONE refresh (each refresh token works once; a replay ends the session server-side).
/** Signing out needs a valid token too: without a renewal the session, or every other device, stayed signed in on the server. */
export function shouldRefresh(status: number, hasToken: boolean, retried: boolean, code: unknown, path: string): boolean {
  return status === 401 && hasToken && !retried && code !== 'step_up_required' && !/^\/(auth(?!\/logout)|login|otp)/.test(path);
}
/** One call in flight at a time, per key (the account: B never waits on, or gets, A's renewal). No key = one for all. */
export function singleFlight<T>(fn: () => Promise<T>, key: () => unknown = () => null): () => Promise<T> {
  const live = new Map<unknown, Promise<T>>();
  return () => { const k = key(); const cur = live.get(k); if (cur) return cur; const p = fn().finally(() => { if (live.get(k) === p) live.delete(k); }); live.set(k, p); return p; };
}
/** True when the person switched account after a request/refresh started: its late answer must change nothing for the new account. */
export function switchedSince(startedAs: string | null | undefined, nowAs: string | null | undefined): boolean { return (startedAs ?? null) !== (nowAs ?? null); }
export type RefreshOutcome = { token: string } | { why: 'none' | 'refused' | 'offline' | 'switched' };
/** After a refresh that gave no token: show "signed out" only when this account really is signed out (refused, or no refresh
 *  token) and the person hasn't switched to another account meanwhile. Offline or a late answer after a switch → no gate. */
export function gateAfterRefresh(o: { why: string }, callerId: string | null | undefined, nowId: string | null | undefined): boolean {
  if (o.why === 'offline' || o.why === 'switched') return false;
  if (o.why === 'refused') return true;                      // that account was just forgotten (activeId is null now): say so
  return !switchedSince(callerId, nowId);
}
/** Only these mean that the sign-in itself is over: the server refuses with 401, and 422 is a stored code it can't read. 429, 5xx and the like are the server's trouble,
 *  400 or 403 would come from something in front of it: nobody is signed out for them (vibeloop3, vibeloop5). */
export const refreshRefused = (status: number, body?: unknown): boolean => {
  if (status === 422) return true;
  if (status !== 401) return false;
  const b = (body && typeof body === 'object' ? body : {}) as { code?: unknown; detail?: unknown };
  return b.code === 'session_ended' || b.detail === 'Session ended — sign in again';   // our server's own no; a 401 page from a proxy or captive portal only waits
};
/** How long no renewal is tried after such trouble. Too many tries (429): what the server asks, at most 5 minutes. Anything else: 5 s, because the server may
 *  have renewed although its answer was lost, and it takes the old code again for only 30 s (refresh_tokens.py GRACE_SEC), of which the request itself may use 20. */
export const refreshPause = (status: number, retryAfter: string | null): number => status !== 429 ? 5_000 : Math.min(300, Math.max(5, parseInt(retryAfter ?? '', 10) || 60)) * 1000;
/** These answers end the account's old session and carry its new one. */
export const renewsSession = (method: string, path: string): boolean => method === 'POST' && /^\/me\/email\/(own|change)\/confirm$/.test(path);
/** Keeps the new session for the account that ASKED, also when another one is on screen by now: never under that one, and without going back.
 *  An account removed from this phone meanwhile gets nothing stored. */
export async function keepRenewed(d: { has: (id: string) => boolean; active: () => string | null; set: (id: string, v: string) => Promise<void>; use: (t: string) => void }, caller: string | null, r: { token?: unknown; refreshToken?: unknown }): Promise<void> {
  const t = r?.token; if (typeof t !== 'string' || !t) return;
  if (caller === d.active()) d.use(t);
  if (!caller || !d.has(caller)) return;
  if (typeof r.refreshToken === 'string' && r.refreshToken) await d.set('rt.' + caller, r.refreshToken);
  await d.set(caller, t);
}

/** The server's own refusal of a phone that proved its sign-in: the account is set to be deleted at this time. Null for every other answer. */
export const deletingAt = (body?: unknown): number | null => { const b = (body && typeof body === 'object' ? body : {}) as { code?: unknown; account?: unknown; deleteAt?: unknown }; return b.code === 'session_ended' && b.account === 'deleting' && typeof b.deleteAt === 'number' && b.deleteAt > 0 ? b.deleteAt : null; };
