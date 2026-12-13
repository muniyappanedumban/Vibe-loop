/** Trends curation as a form instead of raw text (admin polish, 13 Dec). Pins and blocked tags; the server checks states and sizes again. */
export type Pin = { tag: string; states?: string[]; until?: number };
export type Cur = { pinned: Pin[]; blocked: string[] };
export const cleanTag = (raw: string) => raw.trim().replace(/^#+/, '').toLowerCase();
export const statesOf = (raw: string) => [...new Set(raw.toUpperCase().split(/[\s,]+/).filter(Boolean))];
/** A date typed as YYYY-MM-DD is the end of that day in India; empty means no end. */
export const untilOf = (day: string): number | undefined => /^\d{4}-\d{2}-\d{2}$/.test(day) ? Date.parse(day + 'T23:59:59+05:30') : undefined;
export const dayOf = (until?: number): string => until ? new Date(until + 5.5 * 3_600_000).toISOString().slice(0, 10) : '';

export function addPin(c: Cur, tag: string, states: string, day: string): Cur | string {
  const t = cleanTag(tag); if (!t || t.length > 41) return 'Type a hashtag (up to 41 characters).';
  if (c.pinned.some(p => p.tag === t)) return `#${t} is already pinned.`;
  if (c.pinned.length >= 20) return 'Up to 20 pins.';
  if (c.blocked.includes(t)) return `#${t} is blocked. Unblock it first.`;
  const st = statesOf(states); if (st.some(s => !/^[A-Z]{2,4}$/.test(s))) return 'States are short codes such as TN, KA, MH.';
  if (day && untilOf(day) === undefined) return 'The end date is not a date.';
  return { ...c, pinned: [...c.pinned, { tag: t, ...(st.length ? { states: st } : {}), ...(untilOf(day) ? { until: untilOf(day) } : {}) }] };
}
export function addBlock(c: Cur, tag: string): Cur | string {
  const t = cleanTag(tag); if (!t) return 'Type a hashtag.';
  if (c.blocked.includes(t)) return `#${t} is already blocked.`;
  if (c.blocked.length >= 500) return 'Up to 500 blocked hashtags.';
  return { pinned: c.pinned.filter(p => p.tag !== t), blocked: [...c.blocked, t] };
}
