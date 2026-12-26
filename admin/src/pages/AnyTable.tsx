/* UX 54: "Columns" over every table with five or more named columns: hide, show and move them. Kept on this browser for each staff member, page and table. */
import { Fragment, cloneElement, createElement, useLayoutEffect, useRef, useState, type ReactNode } from 'react';
import { getUser } from '../api';
import { loadCols, saveCols, type Cols } from '../tableColumns';
import { arrange, placesOf, withColumns, type El, type Head } from '../tableView';
import { firstLines, nextSort, orderOf, mayBeCut, rowsOf, sorted, sortNames, startsDown, type Sort } from '../tableSort';
import { ColumnPicker } from './ColumnPicker';

/** What a cell says: its words, or what is typed, chosen or ticked in it. */
const said = (c: Element | undefined): string | null => { if (!c) return null; const f = c.querySelector<HTMLInputElement | HTMLSelectElement>('input, select');
  return !f ? c.textContent : f instanceof HTMLSelectElement ? f.selectedOptions[0]?.text ?? '' : f.type === 'checkbox' ? (f.checked ? 'on' : 'off') : f.value; };

function AnyTable({ table, heads, names }: { table: El; heads: Head[] | null; names: string[] | null }) {
  const named = (heads ?? []).filter(h => h.name), uid = getUser()?.id, id = `${location.hash.replace(/^#\/?/, '').split(/[/?]/)[0]}/${named.map(h => h.key).join('|')}`;
  const normal: Cols = { order: named.map(h => h.key), hidden: [] };
  const [mine, setMine] = useState<{ id: string; cols: Cols } | null>(null); const cols = mine?.id === id ? mine.cols : heads ? loadCols(localStorage, id, uid, normal) : normal;
  const same = !cols.hidden.length && cols.order.every((k, i) => k === normal.order[i]); const places = heads && !same ? placesOf(heads, cols) : null;
  // sorting: the cells are read from the page after each drawing, except while somebody works in a row, so that a row never jumps away under a hand
  const dom = useRef<HTMLTableElement>(null), [sort, setSort] = useState<Sort | null>(null), [order, setOrder] = useState<string[]>([]);
  const keys = rowsOf(table).map(r => String(r.key)), at = new Map(order.map((k, i) => [k, i]));
  const shown = sort ? [...rowsOf(table)].sort((a, b) => (at.get(String(a.key)) ?? 1e9) - (at.get(String(b.key)) ?? 1e9)) : rowsOf(table);
  const cells = (col: number): (string | null)[] | null => { const lines = dom.current?.tBodies[0]?.rows, first = lines && firstLines(shown, lines.length), c = places ? places.indexOf(col) : col; if (!first || c < 0) return null;
    const by = new Map(shown.map((r, i) => { const l = lines[first[i]]; return [String(r.key), l && l.cells.length === (places ?? names ?? []).length ? said(l.cells[c]) : null]; })); return keys.map(k => by.get(k) ?? null); };
  const done = useRef<Sort | null>(null);
  useLayoutEffect(() => { if (!sort || !names) { done.current = null; return; } if (done.current === sort && dom.current?.tBodies[0]?.contains(document.activeElement)) return; done.current = sort; const c = cells(sort.col); if (!c) { setSort(null); return; }
    const next = orderOf(c, sort.down, Date.now()).map(i => keys[i]); if (next.length !== order.length || next.some((k, i) => k !== order[i])) setOrder(next); });
  const [cut, setCut] = useState(false);      // a list with its own "Load more" says it better, so no note there
  useLayoutEffect(() => { const c = !!names && mayBeCut(keys.length, [...(dom.current?.closest('.card, .content')?.querySelectorAll('button:not(.thsort)') ?? [])].map(b => b.textContent ?? '')); if (c !== cut) setCut(c); });
  const press = (col: number) => { const c = cells(col); if (c) setSort(nextSort(sort, col, sort?.col === col ? firstDown.current : (firstDown.current = startsDown(c, Date.now())))); }; const firstDown = useRef(false);
  const own = names ? cloneElement(sorted(table, names, sort, order, (n, i) => <button type="button" className="thsort" title="Sort the rows shown here" onClick={() => press(i)}>{n}</button>), { ref: dom } as object) as El : table;
  return <>{heads ? <div className="colrow"><ColumnPicker cols={cols} names={Object.fromEntries(named.map(h => [h.key, h.name]))} normal={normal} set={c => setMine({ id, cols: saveCols(localStorage, id, uid, c) })} /></div> : null}
    {names ? <label className="sortby">Sort by <select value={sort ? `${sort.col} ${sort.down}` : ''} onChange={e => { const [c, d] = e.target.value.split(' '); setSort(e.target.value ? { col: +c, down: d === 'true' } : null); }}><option value="">The list's own order</option>
      {names.flatMap((n, i) => (n && (!places || places.includes(i)) ? [<option key={`${i}u`} value={`${i} false`}>{n}, lowest or A first</option>, <option key={`${i}d`} value={`${i} true`}>{n}, highest or newest first</option>] : []))}</select></label> : null}
    {places && heads ? arrange(own, heads.length, places) : own}
    {cut ? <small role="note">{keys.length.toLocaleString('en-IN')} rows are shown. Long lists stop at a round number, so there may be more that are not here.</small> : null}</>;
}
/** What a card or a gate shows, with the chooser on its tables. */
export const tablesWithColumns = (n: ReactNode): ReactNode => {
  const out = withColumns(n, (table, heads, key) => <AnyTable key={key} table={table} heads={heads} names={sortNames(table)} />);
  return out !== n && Array.isArray(out) ? createElement(Fragment, null, ...out) : out;      // a card's own children keep their places: no keys to ask for
};
/** The same for a table that no card or gate sees, because a component of its own returns it. */
export const Columns = ({ children }: { children: ReactNode }) => <>{tablesWithColumns(children)}</>;
