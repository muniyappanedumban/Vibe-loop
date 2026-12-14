/** When the sign-in token ends, read from the token itself. /app-config also answers people who are not signed in, so an
 *  ended token got the signed-out settings without any error: the tabs, the look and the person's own switches changed for a
 *  moment (the whole app blinked, twice) until the next call renewed the token. Pure. */
const ABC = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_';
function text(b64url: string): string {
  let out = '', bits = 0, n = 0;
  for (const ch of b64url) { const v = ABC.indexOf(ch === '+' ? '-' : ch === '/' ? '_' : ch); if (v < 0) continue; bits = (bits << 6) | v; n += 6; if (n >= 8) { n -= 8; out += String.fromCharCode((bits >> n) & 255); } }
  return out;
}
/** The second the token ends (Unix seconds); null when it cannot be read. */
export function tokenEnds(token: string | null | undefined): number | null {
  const part = typeof token === 'string' ? token.split('.')[1] : undefined; if (!part) return null;
  const m = /"exp"\s*:\s*(\d{9,11})/.exec(text(part)); return m ? Number(m[1]) : null;
}
/** True when the token has ended, or ends within the next half minute. A token that cannot be read counts as still good. */
export const tokenOver = (token: string | null | undefined, nowMs: number, slackSec = 30): boolean => { const e = tokenEnds(token); return e != null && e * 1000 <= nowMs + slackSec * 1000; };
