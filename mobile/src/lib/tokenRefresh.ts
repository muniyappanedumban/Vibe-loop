// Silent access-token refresh rules (security O1: the access token may drop to 60 min). Pure, so node:test covers it.
// - shouldRefresh: which 401s are an expired access token (not a step-up, not the sign-in endpoints, not an already-retried call).
// - singleFlight: concurrent 401s share ONE refresh (each refresh token works once; a replay ends the session server-side).
export function shouldRefresh(status: number, hasToken: boolean, retried: boolean, code: unknown, path: string): boolean {
  return status === 401 && hasToken && !retried && code !== 'step_up_required' && !/^\/(auth|login|otp)/.test(path);
}
export function singleFlight<T>(fn: () => Promise<T>): () => Promise<T> {
  let p: Promise<T> | null = null;
  return () => { if (p) return p; p = fn().finally(() => { p = null; }); return p; };
}
