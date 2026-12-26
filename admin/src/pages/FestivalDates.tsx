// Festival planner, admin side (owner's yes 16 Dec): staff check each festival date before a business sees it. One list: the holidays kept under Support hours.
import { Many, Pick, PickAll } from './BulkBar';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { sure } from '../Ask';
import { festProblem, festWhere, type Fest } from '../shopAds';

const NEW = { date: '', name: '', source: '', states: [] as string[] };
export function FestivalDates() {
  const { Card, Pill } = KIT; const q = useApi<{ items: Fest[] }>('/admin/ads/festivals'), geo = useApi<{ code: string; name: string }[]>('/geo/states'); const [f, setF] = useState(NEW), [tried, setTried] = useState(false), [busy, setBusy] = useState(false), [msg, setMsg] = useState<string | null>(null);
  const stateName = (c: string) => geo.data?.find(s => s.code === c)?.name ?? c; const today = new Date(Date.now() + 19_800_000).toISOString().slice(0, 10), no = festProblem(f, today);
  const run = async (go: () => Promise<unknown>, done: string) => { setBusy(true); setMsg(null); try { await go(); setMsg(done); q.reload(); return true; } catch (e) { setMsg(`Not saved: ${(e as Error).message}`); return false; } finally { setBusy(false); } };
  const save = async () => { setTried(true); if (no) return; if (await run(() => api('/admin/ads/festivals', { method: 'PUT', body: { ...f, name: f.name.trim(), source: f.source.trim() } }), 'Saved. Businesses see it while Festival planner is on.')) { setF(NEW); setTried(false); } };
  const drop = async (x: Fest) => { if (await sure(`Stop showing ${x.name} on ${x.date}? It stays on the holiday list.`)) void run(() => api(`/admin/ads/festivals?date=${x.date}&name=${encodeURIComponent(x.name)}`, { method: 'DELETE' }), 'No longer shown.'); };
  const waiting = (q.data?.items ?? []).filter(x => !x.check).length;
  return <Card title="Festival dates for businesses" extra={waiting ? <Pill tone="gray">{waiting} not checked</Pill> : undefined}>
    <p className="muted">A business sees a festival only after you check its date here. Your name, today's date and where you checked it are kept.</p>{msg ? <p className="note" role="status"><b>{msg}</b></p> : null}
    {q.error ? <p className="muted">The dates could not be read: {q.error}</p> : !q.data ? <p className="muted">Loading…</p> : !q.data.items.length ? <p className="muted">No festivals from today on. Add the first one below.</p> : <Many ids={q.data.items.map(x => x.date + x.name)} name={id => { const x = q.data!.items.find(y => y.date + y.name === id); return x ? `${x.name}, ${x.date}` : id; }} done={q.reload} acts={[{ key: 'stop', name: 'Stop showing', plain: true, note: 'They stay on the holiday list. Check a date again to show it.', no: id => q.data!.items.find(x => x.date + x.name === id)?.check ? null : 'Not shown now', each: id => { const x = q.data!.items.find(y => y.date + y.name === id)!; return api(`/admin/ads/festivals?date=${x.date}&name=${encodeURIComponent(x.name)}`, { method: 'DELETE' }); } }]}>{pk => <div style={{ overflowX: 'auto' }}><table><thead><tr><PickAll p={pk} /><th>Festival</th><th>Date</th><th>Where</th><th>Checked by</th><th /></tr></thead><tbody>
      {q.data!.items.map(x => <tr key={x.date + x.name}><Pick p={pk} id={x.date + x.name} name={x.name} /><td>{x.name}</td><td>{x.date}</td><td>{x.check ? festWhere(x.check.states, stateName) : ''}</td><td>{x.check ? <>{x.check.by}, {new Date(x.check.at).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata' })}<br /><small>{x.check.source}</small></> : 'Not checked: not shown'}</td>
        <td><button className="btn sm ghost" disabled={busy} onClick={() => setF({ date: x.date, name: x.name, source: x.check?.source ?? '', states: x.check?.states ?? [] })}>{x.check ? 'Change' : 'Check'}</button>{x.check ? <button className="btn sm ghost" disabled={busy} onClick={() => void drop(x)}>Stop showing</button> : null}</td></tr>)}</tbody></table></div>}</Many>}
    <h4>Check or add a date</h4>
    <div className="row wrap"><input aria-label="Festival name" placeholder="Pongal" maxLength={80} value={f.name} onChange={e => setF({ ...f, name: e.target.value })} /><input aria-label="Date" type="date" min={today} value={f.date} onChange={e => setF({ ...f, date: e.target.value })} />
      <input aria-label="Where you checked the date" placeholder="Where you checked it" maxLength={200} value={f.source} onChange={e => setF({ ...f, source: e.target.value })} />
      <select aria-label="Add a state" value="" onChange={e => { const c = e.target.value; if (c && !f.states.includes(c)) setF({ ...f, states: [...f.states, c] }); }}><option value="">{f.states.length ? 'Add another state' : 'All of India (or choose states)'}</option>{(geo.data ?? []).map(s => <option key={s.code} value={s.code}>{s.name}</option>)}</select></div>
    {f.states.length ? <div className="row wrap mt">{f.states.map(c => <button key={c} className="btn sm ghost" aria-label={`Remove ${stateName(c)}`} onClick={() => setF({ ...f, states: f.states.filter(s => s !== c) })}>{stateName(c)} ×</button>)}</div> : null}
    {tried && no ? <p className="errbox" role="alert">{no}</p> : null}<div className="row mt"><button className="btn sm" disabled={busy} onClick={() => void save()}>I checked this date</button></div></Card>;
}
