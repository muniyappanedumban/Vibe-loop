/* Error desk: every fault once, kept until somebody solved it and after that too. GET/POST /admin/faults (backend/app/error_desk.py). Shown on Vitals. */
import { useState } from 'react';
import { KIT } from '../App';
import { Quiet } from '../TurnOn';
import { api, useApi } from '../api';
import { codeWord } from '../plainWords';
import { WorkLine, useUrgentFirst } from './WorkMeta';
import { SavedFilterBar } from './SavedFilterBar';

type Fault = { id: string; source: string; place: string; message: string; stack: string; where: string; method?: string | null; rid: string; version?: string | null; platform?: string | null; module: string; severity: 'high' | 'medium' | 'low';
  first: number; last: number; count: number; solved: boolean; back: boolean; log: { at: number; by: string; solved: boolean; note: string }[] };
type Res = { items: Fault[]; more: number; open: number; solved: number; places: { id: string; name: string }[] };
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
const TONE = { high: 'red', medium: 'amber', low: 'gray' } as const, SAY = { high: 'Serious', medium: 'Medium', low: 'Small' };

export function ErrorDesk() {
  const { Card, Pill, Gate } = KIT; const first = useUrgentFirst('faults'); const [source, setSource] = useState(''), [sev, setSev] = useState(''), [state, setState] = useState('open'), [days, setDays] = useState('30'), [typed, setTyped] = useState(''), [q, setQ] = useState('');
  const r = useApi<Res>(`/admin/faults?${new URLSearchParams({ source, severity: sev, state, days, q })}`); const may = useApi<{ perms: string[] }>('/admin/me/permissions').data?.perms ?? [];
  return <Card title="Errors" extra={r.data ? <Pill tone={r.data.open ? 'amber' : 'mint'}>{r.data.open} open</Pill> : null}>
    <p className="muted small">Website, web app, admin, app, server, background work and outside services. The same fault stands here once. When a solved one comes back, it opens again by itself.</p>
    <form className="row wrap" onSubmit={e => { e.preventDefault(); setQ(typed.trim()); }}>
      <select aria-label="Where" value={source} onChange={e => setSource(e.target.value)}><option value="">Everywhere</option>{(r.data?.places ?? []).map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select>
      <select aria-label="How serious" value={sev} onChange={e => setSev(e.target.value)}><option value="">Any severity</option><option value="high">Serious</option><option value="medium">Medium</option><option value="low">Small</option></select>
      <select aria-label="Solved or open" value={state} onChange={e => setState(e.target.value)}><option value="open">Open</option><option value="solved">Solved</option><option value="all">All</option></select>
      <select aria-label="How long back" value={days} onChange={e => setDays(e.target.value)}><option value="1">1 day</option><option value="7">7 days</option><option value="30">30 days</option><option value="365">1 year</option><option value="3650">All</option></select>
      <input aria-label="Search errors" placeholder="Words, page or request number" maxLength={120} value={typed} onChange={e => setTyped(e.target.value)} /><button className="btn sm">Search</button><button type="button" className="btn sm ghost" onClick={r.reload}>Refresh</button></form>
      <SavedFilterBar table="errors" f={{ source: [source, setSource], sev: [sev, setSev], state: [state, setState, 'open'], days: [days, setDays, '30'] }} />
    <Gate rs={[r]}>{() => !r.data!.items.length ? <p className="muted mt">Nothing here.</p> : <><table className="tbl stack mt"><thead><tr><th>Last</th><th>Where</th><th>What</th><th>Times</th><th /></tr></thead><tbody>
      {first(r.data!.items, f => !f.solved && f.id).map(f => <Line key={f.id} f={f} write={may.includes('ops.write')} reload={r.reload} />)}</tbody></table>{r.data!.more ? <p className="note">{r.data!.more} more. Use the filters to see them.</p> : null}</>}</Gate></Card>;
}

function Line({ f, write, reload }: { f: Fault; write: boolean; reload: () => void }) {
  const { Pill } = KIT; const [note, setNote] = useState(''), [busy, setBusy] = useState(false), [msg, setMsg] = useState('');
  const send = async (solved: boolean) => { if (busy) return; setBusy(true); setMsg(''); try { await api(`/admin/faults/${f.id}`, { method: 'POST', body: { solved, note: note.trim() } }); setNote(''); setMsg('Saved successfully.'); reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <tr><td className="small">{when(f.last)}</td><td className="small"><b>{f.place}</b>{f.module ? <div className="muted">{codeWord(f.module)}</div> : null}</td>
    <td className="small"><div className="row wrap"><Pill tone={TONE[f.severity]}>{SAY[f.severity]}</Pill>{f.solved ? <Pill tone="mint">Solved</Pill> : f.back ? <Pill tone="red">Came back</Pill> : null}</div>{f.solved ? null : <WorkLine q="faults" id={f.id} at={f.back ? f.last : f.first} label={f.message.slice(0, 80)} />}
      <details><summary style={{ overflowWrap: 'anywhere' }}>{f.message}</summary>
        <p className="muted small">{[`First ${when(f.first)}`, f.where && `${f.method ?? ''} ${f.where}`.trim(), f.rid && `request ${f.rid}`, f.version && `version ${f.version}`, f.platform].filter(Boolean).join(' · ')}</p>
        {f.stack ? <pre style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere', fontSize: 11 }}>{f.stack}</pre> : null}
        {f.log.map((x, i) => <p key={i} className="small">{when(x.at)}, {x.by}: {x.solved ? 'solved' : 'still open'}{x.note ? `. ${x.note}` : ''}</p>)}
        {write ? <div className="row wrap mt"><input aria-label="Note" placeholder="What was done (optional)" maxLength={500} value={note} onChange={e => setNote(e.target.value)} />
          <button className="btn sm prism" disabled={busy} onClick={() => void send(!f.solved)}>{f.solved ? 'Open again' : 'Solved'}</button>{!f.solved ? <button className="btn sm ghost" disabled={busy || !note.trim()} onClick={() => void send(false)}>Save note</button> : null}</div> : null}
        {msg ? <p className="note" role="status">{msg}</p> : null}</details></td><td>{f.count}</td><td /></tr>;
}

/* Next phase #19 Health board (features.healthBoard, OFF → the server answers 404 and nothing shows). GET /admin/health-board. Real counts only. */
type Area = { area: string; open: number; high: number; total: number; rising: boolean; byDay: Record<string, number> };
type Board = { days: string[]; areas: Area[]; changes: { key: string; kind: string; at: number; by: string; reason: string }[]; note: string };
export function HealthBoard() {
  const { Card, Pill } = KIT; const [days, setDays] = useState('7'); const r = useApi<Board>(`/admin/health-board?days=${days}`);
  if (!r.data) return <Quiet r={r} title="Health board" />; const b = r.data;
  return <Card title="Health board" extra={<select aria-label="How many days" value={days} onChange={e => setDays(e.target.value)}><option value="7">7 days</option><option value="14">14 days</option><option value="30">30 days</option></select>}>
    <p className="muted small">{b.note}</p>
    {!b.areas.length ? <p className="muted mt">No faults in these days.</p> : <div style={{ overflowX: 'auto' }}><table className="tbl mt"><thead><tr><th>Area</th>{b.days.map(d => <th key={d}>{d.slice(5)}</th>)}<th>Open</th><th /></tr></thead><tbody>
      {b.areas.map(a => <tr key={a.area}><td>{a.area}</td>{b.days.map(d => <td key={d}>{a.byDay[d] || ''}</td>)}<td>{a.open}{a.high ? ` (${a.high} serious)` : ''}</td><td>{a.rising ? <Pill tone="red">Rising</Pill> : null}</td></tr>)}
    </tbody></table></div>}
    <h4 className="mt">Switch changes in these days</h4>
    {!b.changes.length ? <p className="muted">None.</p> : <ul className="small">{b.changes.map((c, i) => <li key={i}>{when(c.at)} · {c.key} · {codeWord(c.kind)} · {c.by}{c.reason ? ` · ${c.reason}` : ''}</li>)}</ul>}
  </Card>;
}
