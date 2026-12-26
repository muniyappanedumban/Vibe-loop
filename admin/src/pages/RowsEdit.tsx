/* One editor for the small lists in ListDesks.tsx: the boxes of a row beside each other, a row more, a row less. Saving is the page's own button. */
import type { Col, Typed } from '../rows';

function Box({ c, v, set, off, name }: { c: Col; v: string | boolean; set: (v: string | boolean) => void; off: boolean; name: string }) {
  if (c.kind === 'yes') return <input type="checkbox" aria-label={name} checked={!!v} disabled={off} onChange={e => set(e.target.checked)} />;
  const p = { 'aria-label': name, value: String(v ?? ''), disabled: off, style: { width: c.width ?? (c.kind === 'number' ? 90 : c.kind === 'day' ? 150 : 180) } };
  if (c.kind === 'choice') return <select {...p} onChange={e => set(e.target.value)}><option value="">Choose…</option>{(c.choices ?? []).map(([k, n]) => <option key={k} value={k}>{n}</option>)}</select>;
  return <input {...p} type={c.kind === 'day' ? 'date' : 'text'} inputMode={c.kind === 'number' ? 'decimal' : undefined} maxLength={c.kind ? 20 : c.most ?? 400} placeholder={c.place} onChange={e => set(e.target.value)} />;
}
export function RowsEdit({ rows, cols, set, name, start, can, most = 100 }: { rows: Typed[]; cols: Col[]; set: (rows: Typed[]) => void; name: string; start: Typed; can: boolean; most?: number }) {
  return <>
    {rows.length ? <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr>{cols.map(c => <th key={c.k}>{c.label}</th>)}<th /></tr></thead><tbody>
      {rows.map((r, i) => <tr key={i}>{cols.map(c => <td key={c.k}><Box c={c} v={r[c.k] ?? ''} off={!can} name={`${c.label}, row ${i + 1}`} set={v => set(rows.map((x, j) => (j === i ? { ...x, [c.k]: v } : x)))} /></td>)}
        <td className="r">{can ? <button className="btn sm ghost" aria-label={`Take out row ${i + 1}`} onClick={() => set(rows.filter((_, j) => j !== i))}>Take out</button> : null}</td></tr>)}</tbody></table></div> : <p className="empty">Nothing here yet.</p>}
    {can && rows.length < most ? <button className="btn sm ghost" onClick={() => set([...rows, { ...start }])}>Add {name}</button> : null}
  </>;
}
