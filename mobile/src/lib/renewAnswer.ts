/** What the answer to POST /auth/refresh means. Pure (test/renewAnswer.test.ts). A refusal signs the account out and deletes what it hadn't sent yet,
 *  so only an answer that is certainly OUR server's no counts. A proxy, a firewall, a hotel's login page or a busy server can answer 401, 403 or 400
 *  too: those mean "later", and nothing is lost. */
const ENDED = 'Session ended — sign in again';   // the words of servers from before the code
export type Renewed = { token: string; refreshToken?: string };
export function renewAnswer(status: number, body: any): Renewed | 'refused' | 'later' {
  const b = body && typeof body === 'object' && !Array.isArray(body) ? body : null;
  if (status >= 200 && status < 300) return typeof b?.token === 'string' && b.token.length > 0 ? { token: b.token, refreshToken: typeof b.refreshToken === 'string' && b.refreshToken ? b.refreshToken : undefined } : 'later';
  if (status === 401 && b && (b.code === 'session_ended' || (b.code === undefined && b.detail === ENDED))) return 'refused';
  if (status === 422 && Array.isArray(b?.detail) && b.detail.some((d: any) => Array.isArray(d?.loc) && d.loc[0] === 'body' && d.loc[1] === 'refreshToken')) return 'refused';   // our own check: this token can never work
  // 404 too: a proxy's looks like ours, and a server without this route gives out no refresh tokens, so nobody asks it.
  return 'later';
}
