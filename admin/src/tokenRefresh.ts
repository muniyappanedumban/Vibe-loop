// Silent access-token refresh for staff (security O1: the access token may drop to 60 min). The same rules as the mobile
// app's lib/tokenRefresh.ts (vibeloop4 886c5d72), plus an idle limit for staff. Pure, so `node --test` covers it.
// - shouldRefresh: which 401s are an expired access token (not a step-up, not the sign-in doors, not an already-retried call).
// - singleFlight: concurrent 401s share ONE refresh (each refresh token works once; a replay ends the session on the server).
// - mayRefresh: staff idle limit. A staff tab left alone for STAFF_IDLE_MS is not kept alive by background polling: its next
//   expired token signs it out instead of refreshing. Chosen at 30 min: shorter than a person's 60-min token, because an
//   unattended admin tab can move money and change roles.
export const STAFF_IDLE_MS = 30 * 60 * 1000;

export function shouldRefresh(status: number, hasToken: boolean, retried: boolean, code: unknown, path: string): boolean {
  return status === 401 && hasToken && !retried && code !== 'step_up_required' && code !== 'step_up_wrong' && !/^\/(auth|login|otp|me\/step-up)/.test(path);
}

export function singleFlight<T>(fn: () => Promise<T>): () => Promise<T> {
  let p: Promise<T> | null = null;
  return () => { if (p) return p; p = fn().finally(() => { p = null; }); return p; };
}

export function mayRefresh(lastActivityAt: number, now: number, idleMs: number = STAFF_IDLE_MS): boolean {
  return now - lastActivityAt < idleMs;
}

/** Same sign-in only: is `current` the token `tok` was rotated into (following one or more silent refreshes)? A late 401 is
 *  retried with the current token only then; never after a sign-out and a sign-in as somebody else in the same tab. */
export function sameSignIn(rotated: Map<string, string>, tok: string | null, current: string | null): boolean {
  if (!tok || !current) return false;
  let t: string | undefined = tok; const seen = new Set<string>();
  while (t && !seen.has(t)) { if (t === current) return true; seen.add(t); t = rotated.get(t); }
  return false;
}

/** /auth/refresh answer: a refusal (the refresh token is no good) signs out; a server error is like being offline. */
export function refreshRefused(status: number): boolean { return status === 400 || status === 401 || status === 403 || status === 404; }
