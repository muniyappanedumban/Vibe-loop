/* Support by kind of request (supportKinds, support_kinds.py): times, priority and people per kind; what a ticket is about; how it went. Shown on Vibe Desk only while the switch is on. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { API_URL, api, useApi } from '../api';
import { plainMin, timesProblem, toMin, type KindRow } from '../supportKinds';

export type KindParts = { about?: { type: string; id: string; title: string; sub: string; state: string }; short?: string[]; maybeKind?: string | null; kinds?: { id: string; name: string }[] };
type Go = (fn: () => Promise<unknown>, ok: string, after?: () => void) => Promise<void>;

/** The first lines staff read: made by rules from the ticket itself. */
export function TicketAbout({ x, onKind }: { x: KindParts & { category: string; evidence?: string[] }; onKind: (kind: string) => void }) {
  const name = x.kinds?.find(k => k.id === x.maybeKind)?.name;
  return <>
    {x.short ? <ul className="note" aria-label="In short">{x.short.map(l => <li key={l}>{l}</li>)}</ul> : x.about ? <p className="note">About: {x.about.title}. {x.about.sub}</p> : null}
    {x.kinds ? <div className="row wrap"><label className="row">Kind <select value={x.category} onChange={e => onKind(e.target.value)}>
      {x.kinds.some(k => k.id === x.category) ? null : <option value={x.category}>{x.category.replace(/_/g, ' ')}</option>}{x.kinds.map(k => <option key={k.id} value={k.id}>{k.name}</option>)}</select></label>
      {name ? <button className="btn sm ghost" onClick={() => onKind(x.maybeKind!)}>Looks like “{name}”: use it</button> : null}</div> : null}
    {x.kinds && x.evidence?.length ? <p className="small">Files: {x.evidence.map((u, i) => <a key={u} className="link" href={u.startsWith('/media/') ? API_URL + u : u} target="_blank" rel="noreferrer" style={{ marginRight: 10 }}>File {i + 1}</a>)}</p> : null}
  </>;
}

type Set = { items: KindRow[]; hours: { days: string[]; open: string; close: string }; timezone: string };
export function KindTimes({ go }: { go: Go }) {
  const { Card } = KIT;
  const q = useApi<Set>('/admin/support/kinds'); const [rows, setRows] = useState<KindRow[] | null>(null);
  useEffect(() => { if (q.data) setRows(q.data.items); }, [q.data]);
  if (q.error || !rows || !q.data) return null;      // the switch is off, or not there yet
  const set = (id: string, p: Partial<KindRow>) => setRows(rows.map(r => r.id === id ? { ...r, ...p } : r)); const changed = rows.filter(r => JSON.stringify(r) !== JSON.stringify(q.data!.items.find(x => x.id === r.id))); const bad = timesProblem(changed);
  const h = q.data.hours;
  return <Card title="Times and people for each kind">
    <p className="note">Hours to reply and to solve. Empty means the law’s own limit: 24 hours to reply, 7 days to solve. Support hours now: {h.days.join(', ')}, {h.open} to {h.close}. Change them under Help centre hours.</p>
    <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>Kind</th><th>Reply in (hours)</th><th>Solve in (hours)</th><th>Counted in</th><th>Priority</th><th>Goes to</th><th>Then to</th></tr></thead><tbody>
      {rows.map(r => <tr key={r.id}><td>{r.name}</td>
        {(['reply', 'solve'] as const).map(f => <td key={f}><input key={`${f}${q.data!.items.find(x => x.id === r.id)?.[f] ?? ''}`} aria-label={`${r.name}: hours to ${f}`} type="number" min={0.25} step={0.25} max={f === 'reply' ? 24 : 168} style={{ width: 90 }} defaultValue={r[f] == null ? '' : r[f]! / 60} onChange={e => set(r.id, { [f]: toMin(e.target.value) })} /></td>)}
        <td><select aria-label={`${r.name}: counted in`} value={r.clock} onChange={e => set(r.id, { clock: e.target.value as KindRow['clock'] })}><option value="hours">Support hours</option><option value="always">Day and night</option></select></td>
        <td><select aria-label={`${r.name}: priority`} value={r.priority ?? ''} onChange={e => set(r.id, { priority: (e.target.value || null) as KindRow['priority'] })}><option value="">As usual</option><option value="high">High</option></select></td>
        {(['who', 'higher'] as const).map(f => <td key={f}><input aria-label={`${r.name}: ${f === 'who' ? 'goes to' : 'then to'}`} placeholder="@staff handle" style={{ width: 130 }} value={r[f] ?? ''} onChange={e => set(r.id, { [f]: e.target.value || null })} /></td>)}</tr>)}
    </tbody></table></div>
    {bad ? <p className="small" role="alert">{bad}</p> : null}
    <button className="btn prism mt" disabled={!changed.length || !!bad} onClick={() => go(() => api('/admin/support/kinds', { method: 'PUT', body: Object.fromEntries(changed.map(({ id, name: _n, ...v }) => [id, v])) }), 'Saved successfully.', q.reload)}>Save times</button>
  </Card>;
}

type Rep = { days: number; items: { id: string; name: string; tickets: number; open: number; replyInTime: number; replyLate: number; solveInTime: number; solveLate: number; reopened: number; ratings: number; happy: number | null }[]; onlyNewest: number | null };
export function KindReport() {
  const { Card } = KIT; const [days, setDays] = useState(30); const q = useApi<Rep>(`/admin/support/kinds/report?days=${days}`);
  if (q.error || !q.data) return null;
  const rows = q.data.items.filter(x => x.tickets);
  return <Card title="By kind" extra={<select aria-label="Period" value={days} onChange={e => setDays(+e.target.value)}>{[7, 30, 90].map(d => <option key={d} value={d}>Last {d} days</option>)}</select>}>
    {rows.length === 0 ? <p className="muted">No tickets in this period.</p> : <table className="tbl"><thead><tr><th>Kind</th><th>Tickets</th><th>Open</th><th>Replied in time / late</th><th>Solved in time / late</th><th>Opened again</th><th>Happy</th></tr></thead><tbody>
      {rows.map(x => <tr key={x.id}><td>{x.name}</td><td>{x.tickets}</td><td>{x.open}</td><td>{x.replyInTime} / {x.replyLate}</td><td>{x.solveInTime} / {x.solveLate}</td><td>{x.reopened}</td><td>{x.happy == null ? 'Nobody rated' : `${x.happy} of 5 (${x.ratings})`}</td></tr>)}</tbody></table>}
    {q.data.onlyNewest ? <p className="small" role="status">Only the newest {q.data.onlyNewest} tickets are counted.</p> : null}
    <p className="note">Shortest and longest times are set under Departments &amp; routing, {plainMin(15)} at the least.</p>
  </Card>;
}
