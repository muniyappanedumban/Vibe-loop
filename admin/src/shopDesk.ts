// The Shop page of the admin (owner, 16 Dec). Pure; test/shopDesk.test.ts. The server decides what is shown and checks every change (backend/app/shop_admin.py).
export type Cell = string | number | boolean | null | { paise: number } | { at: number } | { unset: true } | { person: string; name: string };
export type Field = { key: string; name: string; note?: string; kind: 'switch' | 'paise' | 'number' | 'text' | 'choice' | 'date' | 'time' | 'paper' | 'long'; value: string | number | boolean | null; locked?: boolean; choices?: [string, string][] };
export type Desk = { key: string; name: string; group: string };
export type DeskPage = { key: string; name: string; canChange: boolean; opens: boolean; /** the open list holds what waits for staff */ work?: boolean; /** several rows may be changed at once */ many?: boolean; byPlace?: boolean; head?: string[]; rows?: { id: string; cells: Cell[] }[]; settings?: Field[]; next?: string | null; note?: string; from?: number; until?: number; calendar?: Lane[]; tabs?: ([string, string] | { key: string; name: string })[] };
export type Lane = { place: string; area: string; lane: number; bars: { id: string; name: string; from: number; until: number; waits?: boolean }[] };
export type Home = { on: boolean; desks: Desk[]; tiles: { name: string; value: Cell; note?: string; desk?: string }[]; switches: boolean; places: boolean; roles: boolean };
export type Part = { key: string; name: string; line: string; group: string; on: boolean };
/** Since when a row waits: the last time in it. */
export const rowTime = (cells: Cell[]): number | undefined => cells.reduce<number | undefined>((t, c) => (c && typeof c === 'object' && 'at' in c ? c.at : t), undefined);
export const NOT_SET = 'Not set';

const rupees = (p: number) => `₹${(p / 100).toLocaleString('en-IN', { minimumFractionDigits: p % 100 ? 2 : 0, maximumFractionDigits: 2 })}`;
export function cellText(c: Cell | undefined): string {
  if (c === null || c === undefined || c === '') return '';
  if (typeof c === 'object' && 'person' in c) return c.name;
  if (typeof c === 'object') return 'paise' in c ? rupees(c.paise) : 'at' in c ? new Date(c.at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric', hour: 'numeric', minute: '2-digit' }) : NOT_SET;
  return c === true ? 'On' : c === false ? 'Off' : typeof c === 'number' ? c.toLocaleString('en-IN') : c;
}

export const tabPairs = (t: NonNullable<DeskPage['tabs']>): [string, string][] => t.map(x => Array.isArray(x) ? x : [x.key, x.name]);

/** The tabs in the owner's order, one for each group. What is built into this page (@) comes first in its group. Nothing is listed that can't be opened. */
const ORDER = ['Sellers', 'Products', 'Links', 'Orders', 'Home services', 'Plans and fees', 'Places', 'Delivery people', 'Creators', 'Offers', 'Banners', 'Money', 'Support', 'Switches', 'Staff', 'History'];
export function tabsOf(h: Home): { key: string; name: string; desks: Desk[] }[] {
  const own: Desk[] = [...(h.places ? [{ key: '@places', name: 'Services', group: 'Places' }] : []), ...(h.switches ? [{ key: '@switches', name: 'Switches', group: 'Switches' }, { key: '@must', name: 'Must-have', group: 'Switches' }] : []), ...(h.roles ? [{ key: '@staff', name: 'Staff', group: 'Staff' }] : [])];
  const all = [...own, ...h.desks]; const groups = [...ORDER, ...new Set(all.map(d => d.group).filter(g => !ORDER.includes(g)))].filter(g => all.some(d => d.group === g));
  return [...(h.on ? [{ key: 'today', name: 'Today', desks: [] as Desk[] }] : []), ...groups.map(g => ({ key: `g:${g}`, name: g, desks: all.filter(d => d.group === g) }))];
}

/** What was typed, as the server wants it. Empty = not set (null), never 0. */
export function fieldValue(f: Field, typed: string | boolean): { value?: string | number | boolean | null; problem?: string } {
  if (typeof typed === 'boolean') return { value: typed };
  const t = typed.trim(); if (!t) return { value: null };
  if (f.kind === 'paise') return /^\d{1,9}(\.\d{1,2})?$/.test(t) ? { value: Math.round(parseFloat(t) * 100) } : { problem: `${f.name}: an amount in rupees, like 49 or 49.50` };
  if (f.kind === 'number') return /^-?\d{1,9}(\.\d{1,4})?$/.test(t) ? { value: parseFloat(t) } : { problem: `${f.name}: a number` };
  return { value: t };
}
export const typedOf = (f: Field): string | boolean => f.kind === 'switch' ? f.value === true : f.value === null ? '' : f.kind === 'paise' ? String(Number(f.value) / 100) : String(f.value);
export function changes(fields: Field[], typed: Record<string, string | boolean>): { values: Record<string, string | number | boolean | null>; names: string[]; problem: string | null } {
  const values: Record<string, string | number | boolean | null> = {}; const names: string[] = []; let problem: string | null = null;
  for (const f of fields) { if (f.locked || !(f.key in typed)) continue; const r = fieldValue(f, typed[f.key]); if (r.problem) { problem ??= r.problem; continue; }
    if (r.value !== f.value) { values[f.key] = r.value!; names.push(f.name); } }
  return { values, names, problem };
}

/** The extra answers of one action (a warning's text, an amount), as the server gets them; a must-have one that is empty stops it. */
/** "Add a fee", "Add a plan": the card has one thing to do, so its fields are open at once. Behind one more button it looked like an empty form. */
export const opensAtOnce = (id: string, actions?: { key: string; fields?: unknown[] }[]): string | null => id === 'new' && actions?.length === 1 && actions[0].fields?.length ? actions[0].key : null;
export function filledIn(fields: (Field & { must?: boolean })[], typed: Record<string, string | boolean>): { values: Record<string, string | number | boolean | null>; problem: string | null } {
  const values: Record<string, string | number | boolean | null> = {}; let problem: string | null = null;
  for (const f of fields) { const r = fieldValue(f, typed[f.key] ?? typedOf({ ...f, value: f.value ?? null })); if (r.problem) problem ??= r.problem; else if (f.must && r.value === null) problem ??= `${f.name}: please fill this in`; else values[f.key] = r.value!; }
  return { values, problem };
}

/** Pressing a service of a place: its own rule goes open, closed, then as around it. */
export const nextRule = (own: boolean | undefined): boolean | null => own === undefined ? true : own ? false : null;
export const ruleWord = (own: boolean | undefined, now: boolean): string => own === undefined ? (now ? 'Open, as around it' : 'Closed, as around it') : own ? 'Open' : 'Closed';

/** One bar on the calendar, in percent of the shown days; never outside them, never too thin to press. */
export function barAt(b: { from: number; until: number }, from: number, until: number): { left: number; width: number } {
  const all = Math.max(1, until - from); const l = Math.min(98, Math.max(0, ((b.from - from) / all) * 100)); const r = Math.min(100, Math.max(0, ((b.until - from) / all) * 100));
  return { left: l, width: Math.max(2, r - l) };
}
export const indiaDay = (ms: number): string => new Date(ms + 19_800_000).toISOString().slice(0, 10);
/** The marks above the calendar: each day, or each week when there are many days, or each month. */
export function marks(from: number, until: number): { left: number; word: string }[] {
  const DAY = 86_400_000; const days = Math.round((until - from) / DAY); const step = days <= 10 ? 1 : days <= 45 ? 7 : 30; const out: { left: number; word: string }[] = [];
  for (let d = 0; d < days; d += step) out.push({ left: (d / days) * 100, word: new Date(from + d * DAY).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short' }) });
  return out;
}
export const isVideo = (u: string): boolean => /\.(mp4|webm|mov)(\?|$)/i.test(u);
