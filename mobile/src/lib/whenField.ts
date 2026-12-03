/** Typed dates and times. People type them the Indian way, DD-MM-YYYY HH:MM (owner R90). The older YYYY-MM-DD order is still taken. */
type Parts = [y: number, mo: number, d: number, h: number | null, mi: number];
const parts = (s: string): Parts | null => {
  const m = /^(?:(\d{2})-(\d{2})-(\d{4})|(\d{4})-(\d{2})-(\d{2}))(?:[ T](\d{1,2}):(\d{2}))?$/.exec(s.trim()); if (!m) return null;
  const [y, mo, d] = m[1] ? [+m[3], +m[2], +m[1]] : [+m[4], +m[5], +m[6]]; const h = m[7] === undefined ? null : +m[7]; const mi = +(m[8] ?? 0);
  const t = new Date(Date.UTC(y, mo - 1, d));
  return t.getUTCFullYear() === y && t.getUTCMonth() === mo - 1 && t.getUTCDate() === d && (h ?? 0) < 24 && mi < 60 ? [y, mo, d, h, mi] : null;
};
/** Local time in epoch ms; `hour` is used when no time is typed. NaN when it isn't a real date. */
export const parseWhen = (s: string, hour: number): number => { const p = parts(s); return p ? new Date(p[0], p[1] - 1, p[2], p[3] ?? hour, p[4]).getTime() : NaN; };
/** A typed date as YYYY-MM-DD for the server; null when it isn't a real date. */
export const toIsoDate = (s: string): string | null => { const p = parts(s); return p && p[3] === null ? `${p[0]}-${String(p[1]).padStart(2, '0')}-${String(p[2]).padStart(2, '0')}` : null; };
/** The server's YYYY-MM-DD shown as DD-MM-YYYY; anything else is left as it is. */
export const showIsoDate = (s: string): string => s.replace(/^(\d{4})-(\d{2})-(\d{2})$/, '$3-$2-$1');
