// 26 Dec (owner OK six gaps): an admin saves a set of table filters under a name and uses it again (switch adminSavedFilters, OFF).
// Kept in this browser per table; filters are plain words like status=active, never a person's details.
export type Saved = { name: string; f: Record<string, string> };
const key = (table: string) => 'vl.admin.savedFilters.' + table;
export const activeCount = (f: Record<string, string>) => Object.values(f).filter(Boolean).length;
export function addSaved(list: Saved[], name: string, f: Record<string, string>): Saved[] {
  const n = name.trim().slice(0, 40); const clean = Object.fromEntries(Object.entries(f).filter(([, v]) => v));
  if (!n || !activeCount(clean)) return list;
  return [{ name: n, f: clean }, ...list.filter(s => s.name.toLowerCase() !== n.toLowerCase())].slice(0, 12);
}
export function readSaved(table: string): Saved[] { try { const s = localStorage.getItem(key(table)); const v = s ? JSON.parse(s) : []; return Array.isArray(v) ? v : []; } catch { return []; } }
export function writeSaved(table: string, list: Saved[]) { try { localStorage.setItem(key(table), JSON.stringify(list)); } catch { /* private mode: nothing kept */ } }
