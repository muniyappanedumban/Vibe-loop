/* UX 54: choose and order a table's columns (show, hide, move); each staff member's own, kept on this browser (tableColumns.ts).
   The People list uses it; other tables can use it the same way. */
import { moveCol, toggleCol, type Cols } from '../tableColumns';

export function ColumnPicker({ cols, names, normal, set }: { cols: Cols; names: Record<string, string>; normal: Cols; set: (c: Cols) => void }) {
  return <details className="colpick"><summary className="btn sm ghost">Columns</summary>
    <ul>{cols.order.map((k, i) => <li key={k}><label><input type="checkbox" checked={!cols.hidden.includes(k)} onChange={() => set(toggleCol(cols, k))} /> {names[k] ?? k}</label>
      <button className="iconbtn sm" disabled={!i} aria-label={`Move ${names[k] ?? k} up`} onClick={() => set(moveCol(cols, k, -1))}>↑</button>
      <button className="iconbtn sm" disabled={i === cols.order.length - 1} aria-label={`Move ${names[k] ?? k} down`} onClick={() => set(moveCol(cols, k, 1))}>↓</button></li>)}</ul>
    <button className="linkbtn" onClick={() => set({ order: [...normal.order], hidden: [...normal.hidden] })}>Back to the normal columns</button></details>;
}
