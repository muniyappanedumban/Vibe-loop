/** When to come back after the server ended a live connection because of the token (close code 4401). Pure (test/renewPolicy.test.ts).
 *  Many phones are closed in the same minute: each waits a random while first. A connection that keeps being ended waits longer each time. */
export const SPREAD_MS = 8_000, STEADY_MS = 60_000, MAX_WAIT_MS = 5 * 60_000;
export const renewWait = (inARow: number, random: number): number => Math.round(Math.max(0, Math.min(1, random)) * SPREAD_MS + (inARow > 0 ? Math.min(MAX_WAIT_MS, 5_000 * 2 ** Math.min(inARow, 7)) : 0));
/** After asking the server with the token: connect again, wait and ask again, or stop (signed out, switched, suspended). */
export const afterProbe = (status: number | 'ok', code?: string): 'connect' | 'later' | 'stop' => (status === 'ok' ? 'connect' : code === 'account_changed' ? 'stop' : !status || status === 408 || status === 429 || status >= 500 ? 'later' : status === 401 || status === 403 || status === 426 || status === 451 ? 'stop' : 'connect');
/** Only the server's own no ends a sign-in. Too many requests, an error or a proxy's page is not one. */
export const refused = (status: number): boolean => status === 400 || status === 401 || status === 403 || status === 422;
