// 26 Dec (owner OK six gaps): an admin saves a set of table filters under a name and uses it again (switch adminSavedFilters, OFF).
// Kept in this browser per table; filters are plain words like status=active, never a person's details.
export type Saved = { name: string; f: Record<string, string> };
const key = (table: string, staff?: string) => 'vl.admin.savedFilters.' + table + (staff ? '.' + staff : '');      // UX 53: each staff member's own list
/** A filter of a list: what it is now, how to set it, and what it is when nothing is chosen ('' unless told). */
export type Choice = [now: string, set: (v: string) => void, normal?: string];
/** The filters that are on: a choice, and not the normal one. */
export const chosen = (f: Record<string, Choice>): Record<string, string> => Object.fromEntries(Object.entries(f).filter(([, [v, , normal = '']]) => v && v !== normal).map(([k, [v]]) => [k, v]));
export const sameSet = (a: Record<string, string>, b: Record<string, string>): boolean => { const k = Object.keys(a); return k.length === Object.keys(b).length && k.every(x => a[x] === b[x]); };
export const activeCount = (f: Record<string, string>) => Object.values(f).filter(Boolean).length;
export function addSaved(list: Saved[], name: string, f: Record<string, string>): Saved[] {
  const n = name.trim().slice(0, 40); const clean = Object.fromEntries(Object.entries(f).filter(([, v]) => v));
  if (!n || !activeCount(clean)) return list;
  return [{ name: n, f: clean }, ...list.filter(s => s.name.toLowerCase() !== n.toLowerCase())].slice(0, 12);
}
/** UX 53: a saved set gets a new name; an empty name, or one another set has (any case), changes nothing. */
export function renameSaved(list: Saved[], from: string, to: string): Saved[] {
  const n = to.trim().slice(0, 40);
  if (!n || list.some(s => s.name !== from && s.name.toLowerCase() === n.toLowerCase())) return list;
  return list.map(s => (s.name === from ? { ...s, name: n } : s));
}
export function readSaved(table: string, staff?: string): Saved[] { try { const s = localStorage.getItem(key(table, staff)); const v = s ? JSON.parse(s) : []; return Array.isArray(v) ? v : []; } catch { return []; } }
export function writeSaved(table: string, list: Saved[], staff?: string) { try { localStorage.setItem(key(table, staff), JSON.stringify(list)); } catch { /* private mode: nothing kept */ } }
