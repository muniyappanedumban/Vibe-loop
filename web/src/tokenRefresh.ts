// Silent access-token refresh for Adworks web (Security O1: the access token may drop to 60 min). The same rules as the app's
// mobile/src/lib/tokenRefresh.ts (vibeloop4 886c5d72); pure, so node --test covers it (web/test/tokenRefresh.test.ts).
// - shouldRefresh: which 401s are an expired access token (not a step-up, not the sign-in endpoints, not an already-retried call).
// - singleFlight: concurrent 401s share ONE refresh (each refresh token works once; a replay ends the session server-side).
// - after401: refresh once and retry, or sign out once. A refused refresh never loops.
export function shouldRefresh(status: number, hasToken: boolean, retried: boolean, code: unknown, path: string): boolean {
  return status === 401 && hasToken && !retried && code !== 'step_up_required' && !/^\/(auth|login|otp)/.test(path);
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
  signOut: () => void;
};

/** One refresh shared by every caller at that moment. null = no new token (none stored, refused, unreachable, or the person
 *  signed in as someone else meanwhile). A refused refresh token is dropped, so it is never offered again. */
export function makeRefresher(d: RefreshDeps): () => Promise<string | null> {
  return singleFlight(async () => {
    const began = d.getToken(), rt = d.getRefresh();
    if (!began || !rt) return null;
    let r: { status: number; data: unknown };
    try { r = await d.post(rt); } catch { return null; }
    const body = (r.data ?? {}) as { token?: unknown; refreshToken?: unknown };
    if (r.status < 200 || r.status >= 300 || typeof body.token !== 'string') return null;
    if (d.getToken() !== began) return null;      // a late answer belongs to the sign-in it was asked for
    d.save(body.token, typeof body.refreshToken === 'string' ? body.refreshToken : null, began);
    return body.token;
  });
}

/** What to do with a 401 for a call sent with `tok`: retry once with a fresh token, or sign out. Only the first caller for that
 *  sign-in signs out; the others find it already gone. */
export async function after401(d: RefreshDeps, refresh: () => Promise<string | null>, tok: string | null, retried: boolean, code: unknown, path: string)
  : Promise<{ retryWith: string } | { signedOut: boolean }> {
  if (shouldRefresh(401, !!tok, retried, code, path)) { const t = await refresh(); if (t) return { retryWith: t }; }
  if (tok && d.getToken() === tok) { d.signOut(); return { signedOut: true }; }
  return { signedOut: false };
}
