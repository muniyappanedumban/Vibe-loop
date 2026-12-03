// R113: the campaign list's sort and filters. Pure, tested (test/tableSort.test.ts). Works only on what the server sent.
export type SortKey = 'name' | 'status' | 'budget' | 'spent' | 'impressions' | 'startAt';
export type SortDir = 'asc' | 'desc';
export type Sort = { key: SortKey; dir: SortDir } | null;
type Row = { name: string; status: string; budget: number; spent: number; impressions: number | null; startAt: number };

/** A sorted copy (the input is never changed). Ties keep the server's order; missing numbers go last either way. */
export function sortRows<T extends Row>(rows: readonly T[], s: Sort): T[] {
  const out = rows.map((r, i) => [r, i] as const);
  if (!s) return out.map(x => x[0]);
  const m = s.dir === 'asc' ? 1 : -1;
  out.sort(([a, i], [b, j]) => {
    const x = a[s.key], y = b[s.key];
    let c: number;
    if (typeof x === 'string' || typeof y === 'string') c = String(x ?? '').localeCompare(String(y ?? ''), 'en-IN', { sensitivity: 'base', numeric: true }) * m;
    else { const xn = Number.isFinite(x) ? x : null, yn = Number.isFinite(y) ? y : null;
      if (xn == null || yn == null) c = xn == null && yn == null ? 0 : xn == null ? 1 : -1; else c = (xn - yn) * m; }
    return c || i - j;
  });
  return out.map(x => x[0]);
}
/** Clicking a column: a new column starts ascending; the same column flips; a third click clears the sort. */
export function nextSort(s: Sort, key: SortKey): Sort {
  if (!s || s.key !== key) return { key, dir: 'asc' };
  return s.dir === 'asc' ? { key, dir: 'desc' } : null;
}
export const ariaSort = (s: Sort, key: SortKey): 'ascending' | 'descending' | 'none' => s?.key === key ? (s.dir === 'asc' ? 'ascending' : 'descending') : 'none';

/** The status tab's rule (unchanged from before R113) plus an optional name search (case-insensitive, trimmed). */
export function filterRows<T extends { name: string; status: string }>(rows: readonly T[], status: string, text: string): T[] {
  const t = text.trim().toLocaleLowerCase('en-IN');
  return rows.filter(c => (status === 'all' || status === 'archived' || c.status === status || (status === 'active' && c.status === 'approved') || (status === 'draft' && (c.status === 'changes' || c.status === 'rejected')))
    && (!t || c.name.toLocaleLowerCase('en-IN').includes(t)));
}
/** The removable chips for the filters in use. */
export function filterChips(status: string, text: string, label: (s: string) => string): { kind: 'status' | 'text'; label: string }[] {
  const out: { kind: 'status' | 'text'; label: string }[] = [];
  if (status !== 'all') out.push({ kind: 'status', label: `Status: ${label(status)}` });
  if (text.trim()) out.push({ kind: 'text', label: `Name contains “${text.trim()}”` });
  return out;
}
/** Headline counter: "12 / 80", and whether it's near the limit (the last 10%, at least 5 characters). */
export function counter(len: number, max: number) {
  return { text: `${len} / ${max}`, near: len >= max - Math.max(5, Math.ceil(max * 0.1)) };
}
