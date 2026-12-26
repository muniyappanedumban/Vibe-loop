/** The drawing of a restaurant's tables (test/shopTable.test.ts; server: backend/app/shop_tables.py). Places are 0 to 100 across and down one floor. */
export const MARKS = ['family', 'couple', 'group', 'private', 'access', 'outdoor'] as const;
export type Mark = typeof MARKS[number];
export type Drawn = { id?: string; no: string; floor: string; area: string; seats: number; least: number; marks: string[]; joins: string[]; x: number; y: number; w: number; h: number };
const clamp = (n: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, Math.round(n)));
/** A table never leaves the floor. */
export const inside = <X extends Drawn>(t: X): X => { const w = clamp(t.w, 6, 60), h = clamp(t.h, 6, 60); return { ...t, w, h, x: clamp(t.x, 0, Math.min(99, 100 - w)), y: clamp(t.y, 0, Math.min(99, 100 - h)) }; };
/** One table changed. A new number is written in the tables joined to it too; a table that goes to another floor is joined to nobody. */
export function change(ts: Drawn[], i: number, v: Partial<Drawn>): Drawn[] {
  const old = ts[i], now = inside({ ...old, ...v }), away = now.floor !== old.floor;
  return ts.map((t, k) => (k === i ? { ...now, joins: away ? [] : now.joins } : { ...t, joins: away ? t.joins.filter(n => n !== old.no) : t.joins.map(n => (n === old.no ? now.no : n)) }));
}
export const without = (ts: Drawn[], i: number): Drawn[] => ts.filter((_, k) => k !== i).map(t => ({ ...t, joins: t.joins.filter(n => n !== ts[i].no) }));
/** Joined on both sides, or on none. */
export const join = (ts: Drawn[], i: number, no: string): Drawn[] => { const a = ts[i], on = a.joins.includes(no) || !!ts.find(t => t.no === no)?.joins.includes(a.no); const set = (js: string[], n: string) => (on ? js.filter(x => x !== n) : [...new Set([...js, n])]); return ts.map((t, k) => (k === i ? { ...t, joins: set(t.joins, no) } : t.no === no ? { ...t, joins: set(t.joins, a.no) } : t)); };
export function fresh(ts: Drawn[], floor: string): Drawn { let n = ts.length + 1; while (ts.some(t => t.no === String(n))) n++; const k = ts.filter(t => t.floor === floor).length; return { no: String(n), floor, area: '', seats: 4, least: 1, marks: [], joins: [], x: (k % 6) * 16, y: (Math.floor(k / 6) % 6) * 16, w: 12, h: 12 }; }
/** What stops the drawing from being saved: the number of the table, or null. */
export const wrong = (ts: Drawn[]): string | null => ts.find((t, i) => !t.no.trim() || !(t.seats >= 1 && t.seats <= 100) || !(t.least >= 1 && t.least <= t.seats) || ts.some((o, k) => k !== i && o.no.trim().toLowerCase() === t.no.trim().toLowerCase()))?.no ?? null;
export const floorsOf = (ts: { floor: string }[]): string[] => [...new Set(ts.map(t => t.floor))].sort();
