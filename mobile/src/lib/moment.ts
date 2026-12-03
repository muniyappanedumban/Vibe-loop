// Moment Cards (features.momentCards, OFF): a Drop that opens at a point in time, or as a short excerpt.
// A moment only ever narrows the author's own trim, so footage the author cut stays cut.
import { trimOf } from './trim';
type Edit = { trimStart?: number; trimEnd?: number } | null | undefined;
const num = (x: unknown) => { const n = typeof x === 'number' ? x : typeof x === 'string' && /^\d{1,6}(\.\d+)?$/.test(x) ? Number(x) : NaN; return Number.isFinite(n) && n >= 0 ? n : null; };
/** The trim to play for ?t=…&end=…, or null: play the Drop as it is. */
export function momentTrim(edit: Edit, t: unknown, end?: unknown): { trimStart: number; trimEnd: number } | null {
  const at = num(t); if (at === null) return null;
  const own = trimOf(edit) ?? { a: 0, b: 0 }; const a = Math.max(own.a, at); if (own.b && a >= own.b) return null;
  const e = num(end); if (e !== null && e <= a) return null;
  const b = e === null ? own.b : own.b ? Math.min(e, own.b) : e;
  return a === own.a && b === own.b ? null : { trimStart: a, trimEnd: b };
}
/** Is this second part of what people can see? */
export const inTrim = (edit: Edit, s: number) => { const own = trimOf(edit); return !own || (s >= own.a && (!own.b || s <= own.b)); };
/** "75" or "1:15" → 75. null = not a time. */
export function seconds(s: string): number | null {
  const m = /^(?:(\d{1,3}):([0-5]?\d)|(\d{1,5}))(\.\d)?$/.exec(s.trim()); if (!m) return null;
  return (m[3] != null ? Number(m[3]) : Number(m[1]) * 60 + Number(m[2])) + Number(m[4] ?? 0);
}
/** The time in a shared post link: only plain numbers are taken. */
export function momentOf(url: string): { t: string; end?: string } | null {
  const q = /\/p\/[^?#]*\?([^#]*)/.exec(url)?.[1]; if (!q) return null;
  const get = (k: string) => new RegExp(`(?:^|&)${k}=(\\d{1,6}(?:\\.\\d)?)(?=&|$)`).exec(q)?.[1];
  const t = get('t'), end = get('end'); return t == null ? null : { t, ...(end ? { end } : {}) };
}
