// The Shop page of the admin (owner, 16 Dec). Pure; test/shopDesk.test.ts. The server decides what is shown and checks every change (backend/app/shop_admin.py).
export type Cell = string | number | boolean | null | { paise: number } | { at: number } | { unset: true };
export type Field = { key: string; name: string; note?: string; kind: 'switch' | 'paise' | 'number' | 'text' | 'choice'; value: string | number | boolean | null; locked?: boolean; choices?: [string, string][] };
export type Desk = { key: string; name: string; group: string };
export type DeskPage = { key: string; name: string; canChange: boolean; opens: boolean; head?: string[]; rows?: { id: string; cells: Cell[] }[]; settings?: Field[]; next?: string | null; note?: string; tabs?: [string, string][] };
export type Home = { on: boolean; desks: Desk[]; tiles: { name: string; value: Cell; note?: string; desk?: string }[]; switches: boolean; places: boolean; roles: boolean };
export type Part = { key: string; name: string; line: string; group: string; on: boolean };
export const NOT_SET = 'Not set';

const rupees = (p: number) => `₹${(p / 100).toLocaleString('en-IN', { minimumFractionDigits: p % 100 ? 2 : 0, maximumFractionDigits: 2 })}`;
export function cellText(c: Cell | undefined): string {
  if (c === null || c === undefined || c === '') return '';
  if (typeof c === 'object') return 'paise' in c ? rupees(c.paise) : 'at' in c ? new Date(c.at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric', hour: 'numeric', minute: '2-digit' }) : NOT_SET;
  return c === true ? 'On' : c === false ? 'Off' : typeof c === 'number' ? c.toLocaleString('en-IN') : c;
}

/** The tabs in the owner's order: desks with one name per group, then what is built in. Nothing is listed that can't be opened. */
export function tabsOf(h: Home): { key: string; name: string; desks: Desk[] }[] {
  const out: { key: string; name: string; desks: Desk[] }[] = h.on ? [{ key: 'today', name: 'Today', desks: [] }] : [];
  for (const d of h.desks) { const t = out.find(x => x.key === `g:${d.group}`); if (t) t.desks.push(d); else out.push({ key: `g:${d.group}`, name: d.group, desks: [d] }); }
  const at = out.findIndex(x => x.name === 'History'); const mine = [...(h.places ? [{ key: 'places', name: 'Places', desks: [] as Desk[] }] : []), ...(h.switches ? [{ key: 'switches', name: 'Switches', desks: [] }, { key: 'must', name: 'Must-have', desks: [] }] : []), ...(h.roles ? [{ key: 'staff', name: 'Staff', desks: [] }] : [])];
  const own = out.findIndex(x => x.key === 'g:Places');      // rules for places sit in the same tab as the places
  if (own >= 0 && h.places) { mine[0].desks = out[own].desks; out.splice(own, 1); }
  const i = out.findIndex(x => x.name === 'History'); out.splice(at < 0 ? out.length : i, 0, ...mine); return out;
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
export function filledIn(fields: (Field & { must?: boolean })[], typed: Record<string, string | boolean>): { values: Record<string, string | number | boolean | null>; problem: string | null } {
  const values: Record<string, string | number | boolean | null> = {}; let problem: string | null = null;
  for (const f of fields) { const r = fieldValue(f, typed[f.key] ?? typedOf({ ...f, value: f.value ?? null })); if (r.problem) problem ??= r.problem; else if (f.must && r.value === null) problem ??= `${f.name}: please fill this in`; else values[f.key] = r.value!; }
  return { values, problem };
}

/** Pressing a service of a place: its own rule goes open, closed, then as around it. */
export const nextRule = (own: boolean | undefined): boolean | null => own === undefined ? true : own ? false : null;
export const ruleWord = (own: boolean | undefined, now: boolean): string => own === undefined ? (now ? 'Open, as around it' : 'Closed, as around it') : own ? 'Open' : 'Closed';
