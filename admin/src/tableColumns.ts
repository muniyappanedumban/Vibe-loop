// UX 54: each staff member's own table columns (show, hide, order), kept on this browser (localStorage, per staff id).
// Pure apart from the store passed in; test/uxLane5.test.ts. Saved filters are savedFilters.ts (switch adminSavedFilters).
export type Store = { getItem(k: string): string | null; setItem(k: string, v: string): void };
export type Cols = { order: string[]; hidden: string[] };
const ckey = (table: string, staff: string | undefined) => `vl-cols:${table}:${staff ?? 'staff'}`;
const read = <T,>(s: Store, k: string, d: T): T => { try { const v = JSON.parse(s.getItem(k) ?? 'null'); return v ?? d; } catch { return d; } };

/** The saved order and hidden columns, else the normal ones; a column added later shows (or stays hidden, as normal) at the end; one removed is forgotten. */
export function loadCols(s: Store, table: string, staff: string | undefined, normal: Cols): Cols {
  const all = normal.order; const c = read<Partial<Cols> | null>(s, ckey(table, staff), null);
  if (!c || !Array.isArray(c.order)) return { order: [...all], hidden: [...normal.hidden] };
  const old = c.order.filter(k => all.includes(k)), added = all.filter(k => !old.includes(k));
  return { order: [...old, ...added], hidden: [...(c.hidden ?? []).filter(k => all.includes(k)), ...added.filter(k => normal.hidden.includes(k))] };
}
export const saveCols = (s: Store, table: string, staff: string | undefined, c: Cols): Cols => { s.setItem(ckey(table, staff), JSON.stringify(c)); return c; };
export const shownCols = (c: Cols): string[] => c.order.filter(k => !c.hidden.includes(k));
export function moveCol(c: Cols, key: string, by: -1 | 1): Cols {
  const i = c.order.indexOf(key), j = i + by; if (i < 0 || j < 0 || j >= c.order.length) return c;
  const order = [...c.order]; [order[i], order[j]] = [order[j], order[i]]; return { ...c, order };
}
/** Hide or show one column; the last shown one stays. */
export const toggleCol = (c: Cols, key: string): Cols => c.hidden.includes(key) ? { ...c, hidden: c.hidden.filter(k => k !== key) } : shownCols(c).length <= 1 ? c : { ...c, hidden: [...c.hidden, key] };
