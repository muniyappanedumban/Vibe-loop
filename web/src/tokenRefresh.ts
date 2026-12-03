// Silent access-token refresh for Adworks web (Security O1: the access token may drop to 60 min). The same rules as the app's
// mobile/src/lib/tokenRefresh.ts (vibeloop4 886c5d72); pure, so node --test covers it (web/test/tokenRefresh.test.ts).
// - shouldRefresh: which 401s are an expired access token (not a step-up, not the sign-in endpoints, not an already-retried call).
// - singleFlight: concurrent 401s share ONE refresh (each refresh token works once; a replay ends the session server-side).
// - after401: refresh once and retry, or sign out once. A refused refresh never loops.
export function shouldRefresh(status: number, hasToken: boolean, retried: boolean, code: unknown, path: string): boolean {
  return status === 401 && hasToken && !retried && code !== 'step_up_required' && !/^\/(auth(?!\/logout)|login|otp)/.test(path);
}
export function singleFlight<T>(fn: () => Promise<T>): () => Promise<T> {
  let p: Promise<T> | null = null;
  return () => { if (p) return p; p = fn().finally(() => { p = null; }); return p; };
}

export type RefreshDeps = {
  getToken: () => string | null;
  getRefresh: () => string | null;
  /** POST /auth/refresh {refreshToken}; resolves with the status and the parsed body, rejects when the server can't be reached. */
  post: (refreshToken: string) => Promise<{ status: number; data: unknown }>;
  /** Store the new pair (only called while the same sign-in is still current). */
  save: (token: string, refreshToken: string | null, was: string) => void;
  /** The person switched account while the refresh ran: the old account's saved copy takes the new pair (its old refresh
   *  token is spent on the server), and the account signed in now is not touched. */
  saveFor: (was: string, token: string, refreshToken: string | null) => void;
  signOut: () => void;
};

/** One refresh shared by every caller at that moment. A token = the new access token. null = refused or nothing to offer (no
 *  refresh token, a 401/403/404 from /auth/refresh, a malformed answer, or the person signed in as someone else meanwhile).
 *  OFFLINE = the server couldn't be reached, was busy (429) or failed (5xx): the session is kept, since the refresh token may still be good. */
export const OFFLINE = 'offline' as const;
export type Refresher = (() => Promise<string | null | typeof OFFLINE>) & { rotated: Map<string, string> };
export function makeRefresher(d: RefreshDeps): Refresher {
  const rotated = new Map<string, string>();      // old access token → the one it was swapped for (this tab only)
  return Object.assign(singleFlight(async () => {
    const began = d.getToken(), rt = d.getRefresh();
    if (!began || !rt) return null;
    let r: { status: number; data: unknown };
    try { r = await d.post(rt); } catch { return OFFLINE; }
    if (r.status >= 500 || r.status === 429 || r.status === 408 || r.status === 0) return OFFLINE;      // busy or too many tries: nobody said no
    const body = (r.data ?? {}) as { token?: unknown; refreshToken?: unknown };
    if (r.status < 200 || r.status >= 300 || typeof body.token !== 'string') return null;
    const nextRt = typeof body.refreshToken === 'string' ? body.refreshToken : null;
    if (d.getToken() !== began) { d.saveFor(began, body.token, nextRt); return null; }      // a late answer belongs to the sign-in it was asked for (vibeloop4 M1)
    d.save(body.token, nextRt, began);
    rotated.set(began, body.token); if (rotated.size > 20) rotated.delete(rotated.keys().next().value as string);
    return body.token;
  }), { rotated });
}

/** An upload or download: sent again once when the access token had expired. `stepUp`: the 401 asks for a confirmation, which isn't an expired token. */
export async function sendFresh(d: RefreshDeps, refresh: Refresher, path: string, call: (tok: string) => Promise<Response>, stepUp: (data: unknown) => boolean = () => false): Promise<Response> {
  const tok = d.getToken(); const r = await call(tok ?? '');
  if (r.status !== 401 || stepUp(await r.clone().json().catch(() => null))) return r;
  const next = await after401(d, refresh, tok, false, undefined, path);
  if ('offline' in next) throw new TypeError('offline');
  return 'retryWith' in next ? call(next.retryWith) : r;
}

/** What to do with a 401 for a call sent with `tok`: retry once with a fresh token, keep the session when the server can't be
 *  reached, or sign out. Only the first caller for that sign-in signs out; the others find it already gone. */
export async function after401(d: RefreshDeps, refresh: Refresher, tok: string | null, retried: boolean, code: unknown, path: string)
  : Promise<{ retryWith: string } | { offline: true } | { signedOut: boolean }> {
  if (shouldRefresh(401, !!tok, retried, code, path)) {
    const now = d.getToken();
    if (now && tok && refresh.rotated.get(tok) === now) return { retryWith: now };      // another call already swapped THIS sign-in's token: use it, don't rotate again (never another account's)
    const t = await refresh();
    if (t === OFFLINE) return { offline: true };
    if (t) return { retryWith: t };
  }
  if (tok && d.getToken() === tok) { d.signOut(); return { signedOut: true }; }
  return { signedOut: false };
}
