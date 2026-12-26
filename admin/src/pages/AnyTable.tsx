/* UX 54: "Columns" over every table with five or more named columns: hide, show and move them. Kept on this browser for each staff member, page and table. */
import { useState, type ReactNode } from 'react';
import { getUser } from '../api';
import { loadCols, saveCols, type Cols } from '../tableColumns';
import { arrange, placesOf, withColumns, type El, type Head } from '../tableView';
import { ColumnPicker } from './ColumnPicker';

function AnyTable({ table, heads }: { table: El; heads: Head[] }) {
  const named = heads.filter(h => h.name), uid = getUser()?.id, id = `${location.hash.replace(/^#\/?/, '').split(/[/?]/)[0]}/${named.map(h => h.key).join('|')}`;
  const normal: Cols = { order: named.map(h => h.key), hidden: [] };
  const [mine, setMine] = useState<{ id: string; cols: Cols } | null>(null); const cols = mine?.id === id ? mine.cols : loadCols(localStorage, id, uid, normal);
  const same = !cols.hidden.length && cols.order.every((k, i) => k === normal.order[i]);
  return <><div className="colrow"><ColumnPicker cols={cols} names={Object.fromEntries(named.map(h => [h.key, h.name]))} normal={normal} set={c => setMine({ id, cols: saveCols(localStorage, id, uid, c) })} /></div>
    {same ? table : arrange(table, heads.length, placesOf(heads, cols))}</>;
}
/** What a card or a gate shows, with the chooser on its tables. */
export const tablesWithColumns = (n: ReactNode): ReactNode => withColumns(n, (table, heads, key) => <AnyTable key={key} table={table} heads={heads} />);
/** The same for a table that no card or gate sees, because a component of its own returns it. */
export const Columns = ({ children }: { children: ReactNode }) => <>{tablesWithColumns(children)}</>;
