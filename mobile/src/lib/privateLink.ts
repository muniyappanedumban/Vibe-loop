// Private share links: the plain parts (no network), so they can be tested.
export const HOURS: [number, string][] = [[1, '1 hour'], [24, '1 day'], [72, '3 days'], [168, '7 days']];
export const VIEWS: [number, string][] = [[0, 'Any number of times'], [1, 'Once'], [5, '5 times'], [20, '20 times']];
const TOKEN = /^[A-Za-z0-9_-]{10,64}$/;
/** The link a person can tap or paste. It opens only inside the app (incoming.ts allow-list), never a web page. */
export const linkOf = (token: string) => `loopvib://open/PrivateLink?token=${token}`;
/** A pasted link, or the bare token, to the token; '' when it is neither. */
export function tokenOf(raw: string): string {
  const t = (raw || '').trim(); if (t.length > 300) return '';
  const m = /^(?:loopvib|vibeloop):\/\/open\/PrivateLink\/?\?token=([A-Za-z0-9_-]+)$/i.exec(t);
  const tok = m ? m[1] : t; return TOKEN.test(tok) ? tok : '';
}
export function untilText(l: { until: number; maxViews: number | null; views: number }, now: number): string {
  const h = Math.max(0, Math.ceil((l.until - now) / 3_600_000));
  const left = h >= 48 ? `${Math.ceil(h / 24)} days left` : h > 1 ? `${h} hours left` : 'under 1 hour left';
  return l.maxViews ? `${left} · opened ${l.views} of ${l.maxViews}` : `${left} · opened ${l.views}`;
}
