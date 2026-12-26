/* UX 54: what a table's columns are, and the same table with some of them hidden or moved. Card and Gate (App.tsx) pass what they show through withColumns(), so a page
   needs nothing for it: every table with five or more named columns has a chooser (pages/AnyTable.tsx). Left alone: a table whose rows are made by a component or don't
   match its head, one with a chooser of its own (data-columns="own"), one whose heads are days or numbers, and one without rows. Pure; test/tableView.test.ts. */
import { Children, Fragment, cloneElement, isValidElement, type ReactElement, type ReactNode } from 'react';
import { shownCols, type Cols } from './tableColumns';
import { sortNames } from './tableSort';

export type El = ReactElement<{ children?: ReactNode; colSpan?: number; 'data-columns'?: string }>;
/** One column. Without a name (the buttons at the end, a tick box in front) it keeps its place and is always shown. */
export type Head = { key: string; name: string };
const LEAST = 5;
const el = (n: ReactNode): n is El => isValidElement(n);
const flat = (n: ReactNode): El[] => (Array.isArray(n) ? n.flatMap(flat) : el(n) ? [n] : []);
const words = (n: ReactNode): string => (typeof n === 'string' || typeof n === 'number' ? String(n) : Array.isArray(n) ? n.map(words).join('') : el(n) ? words(n.props.children) : '');
const rowsOf = (n: ReactNode): El[] => flat(n).flatMap(r => (r.type === Fragment ? rowsOf(r.props.children) : [r]));
const width = (cells: El[]) => cells.reduce((s, c) => s + (Number(c.props.colSpan) || 1), 0);

export function headsOf(table: El): Head[] | null {
  const parts = flat(table.props.children), top = parts.filter(p => p.type === 'thead').flatMap(p => rowsOf(p.props.children));
  if (table.props['data-columns'] === 'own' || top.length !== 1 || top[0].type !== 'tr') return null;
  const seen = new Map<string, number>();
  const heads = flat(top[0].props.children).map((c, i) => { const name = c.type === 'th' && !c.props.colSpan ? words(c.props.children).replace(/\s+/g, ' ').trim() : ''; const n = (seen.get(name) ?? 0) + 1; seen.set(name, n);
    return { key: name ? (n > 1 ? `${name} ${n}` : name) : `#${i}`, name }; });
  const named = heads.filter(h => h.name); if (named.length < LEAST || named.some(h => /^\d/.test(h.name)) || parts.some(p => p.type === 'colgroup')) return null;
  const rows = parts.filter(p => p.type !== 'thead').flatMap(p => (p.type === 'tbody' || p.type === 'tfoot' ? rowsOf(p.props.children) : [p])); let full = false;
  for (const r of rows) { if (r.type !== 'tr') return null; const cells = flat(r.props.children); if (width(cells) !== heads.length) return null; full ||= cells.length === heads.length; }
  return full ? heads : null;
}
/** The places of the shown columns, in the person's order; a column without a name stays where it is. */
export function placesOf(heads: Head[], cols: Cols): number[] {
  const next = shownCols(cols).map(k => heads.findIndex(h => h.key === k)).filter(i => i >= 0);
  return heads.flatMap((h, i) => (h.name ? next.splice(0, 1) : [i]));
}
/** The same table with only these columns, in this order. A row over several columns ("Nothing here", a total) gets as much narrower. */
export function arrange(table: El, count: number, places: number[]): El {
  const row = (n: ReactNode): ReactNode => {
    if (Array.isArray(n)) return n.map(row); if (!el(n)) return n;
    if (n.type === Fragment) return cloneElement(n, undefined, ...[row(n.props.children)].flat());
    if (n.type !== 'tr') return n;
    const cells = Children.toArray(n.props.children).filter(el);
    if (cells.length === count) return cloneElement(n, undefined, places.map(i => cells[i]));
    let less = count - places.length;
    return cloneElement(n, undefined, cells.map(c => { const w = Number(c.props.colSpan) || 1, cut = Math.min(less, w - 1); less -= cut; return cut ? cloneElement(c, { colSpan: w - cut }) : c; }));
  };
  const parts = [table.props.children].flat().map(p => (el(p) && ['thead', 'tbody', 'tfoot'].includes(p.type as string) ? cloneElement(p, undefined, ...[row(p.props.children)].flat()) : p));
  return cloneElement(table, undefined, ...parts);
}
/** Looks through what a card shows and gives each such table to `wrap`. Nothing to choose: the very same nodes come back. */
export function withColumns(n: ReactNode, wrap: (table: El, heads: Head[] | null, key: string) => ReactNode, at = '0'): ReactNode {
  if (Array.isArray(n)) { let same = true; const out = n.map((c, i) => { const x = withColumns(c, wrap, `${at}.${i}`); if (x !== c) same = false; return x; }); return same ? n : out; }
  if (!el(n)) return n;
  if (n.type === 'table') { const heads = headsOf(n); return heads || sortNames(n) ? wrap(n, heads, n.key ?? `cols${at}`) : n; }
  if (typeof n.type !== 'string' && n.type !== Fragment) return n;      // a component has its own card
  const kids = n.props.children, out = withColumns(kids, wrap, at); if (out === kids) return n;
  return Array.isArray(out) ? cloneElement(n, undefined, ...out) : cloneElement(n, undefined, out);
}
