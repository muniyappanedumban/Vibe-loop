/* Ops desk (owner 20 Dec; backend/app/ops_desk.py, switch opsDesk OFF): our staff's shifts and who is on duty now, the time limits for shop
   orders, stores and rides, and the ones running late. Saving needs a reason; nothing here changes an order or a ride. */
import { PersonBox } from './PersonBox';
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';
import { codeWord } from '../plainWords';

type Shift = { staff: string; day: string; start: string; end: string; role: string };
type Roster = { shifts: Shift[]; note: string; by?: string };
type Duty = { now: string; onDuty: (Shift & { handle: string | null })[]; note: string };
type Sla = { shop: Record<string, number>; lift: Record<string, number>; states: { shop: string[]; lift: string[] } };
type Late = { late: { kind: string; id: string; number?: string; order?: string; state: string; lateMin: number }[]; count: number };
const NAMES: Record<string, string> = { placed: 'Store has not answered', accepted: 'Accepted, not packed', packed: 'Packed, not sent', picked_up: 'On the way', came_back: 'Came back',
  asking: 'Ride asked, no driver', paying: 'Paying', booked: 'Booked, driver not there', here: 'Driver there, not started', riding: 'Riding' };

export function OpsDesk() {
  const { Card, Pill } = KIT;
  const r = useApi<Roster>('/admin/ops/roster'); const d = useApi<Duty>('/admin/ops/on-duty'); const s = useApi<Sla>('/admin/ops/sla'); const l = useApi<Late>('/admin/ops/late');
  const [shifts, setShifts] = useState<Shift[]>([]); const [note, setNote] = useState(''); const [lim, setLim] = useState<{ shop: Record<string, number>; lift: Record<string, number> }>({ shop: {}, lift: {} });
  const [why, setWhy] = useState(''); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  useEffect(() => { if (r.data) { setShifts(r.data.shifts); setNote(r.data.note); } }, [r.data]);
  useEffect(() => { if (s.data) setLim({ shop: s.data.shop, lift: s.data.lift }); }, [s.data]);
  if (r.error) return <Card title="Ops desk"><Off r={r} /></Card>;
  const save = async (path: string, body: object, done: () => void) => { if (why.trim().length < 5) { setMsg('Write a reason of at least 5 characters first.'); return; }
    setBusy(true); setMsg(null); try { await api(path, { method: 'PUT', body: { ...body, reason: why.trim() } }); setMsg('Saved successfully.'); done(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const set = (i: number, k: keyof Shift, v: string) => setShifts(shifts.map((x, j) => (j === i ? { ...x, [k]: v } : x)));
  const today = new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Kolkata' });
  return <div className="grid">
    <Card title={`On duty now${d.data ? ` · ${d.data.now}` : ''}`}>
      {d.data && !d.data.onDuty.length ? <p className="muted small">Nobody is on shift right now.</p> : null}
      {d.data?.onDuty.map((x, i) => <p key={i} className="small"><b>{x.handle ?? x.staff}</b> · {codeWord(x.role)} · {x.start} to {x.end}</p>)}
      {d.data?.note ? <p className="small">Hand-over: {d.data.note}</p> : null}
    </Card>
    <Card title="Reason for any change (kept in the audit log)"><input aria-label="Reason" value={why} maxLength={300} onChange={e => setWhy(e.target.value)} />{msg ? <p className="muted small" role="status">{msg}</p> : null}</Card>
    <Card title="Shifts">
      {!shifts.length ? <p className="muted small">No shifts yet. Add one per person and day; a shift that ends before it starts runs past midnight.</p> : null}
      {shifts.map((x, i) => <div key={i} className="row">
        <PersonBox aria-label="Staff account ID" placeholder="Staff name or ID" value={x.staff} onChange={e => set(i, 'staff', e.target.value)} />
        <input aria-label="Day" type="date" value={x.day} onChange={e => set(i, 'day', e.target.value)} />
        <input aria-label="Start" type="time" value={x.start} onChange={e => set(i, 'start', e.target.value)} />
        <input aria-label="End" type="time" value={x.end} onChange={e => set(i, 'end', e.target.value)} />
        <input aria-label="Role" value={x.role} onChange={e => set(i, 'role', e.target.value)} />
        <button className="btn sm ghost" onClick={() => setShifts(shifts.filter((_, j) => j !== i))}>Remove</button></div>)}
      <label>Hand-over note <input value={note} maxLength={500} onChange={e => setNote(e.target.value)} /></label>
      <div className="row mt"><button className="btn ghost" onClick={() => setShifts([...shifts, { staff: '', day: today, start: '09:00', end: '17:00', role: 'support' }])}>Add a shift</button>
        <button className="btn" disabled={busy} onClick={() => save('/admin/ops/roster', { shifts, note }, () => { r.reload(); d.reload(); })}>Save shifts</button></div>
    </Card>
    <Card title="Time limits (minutes; 0 = no limit)">
      {s.data ? (['shop', 'lift'] as const).map(k => <div key={k}><h4>{k === 'shop' ? 'Shop orders and stores' : 'Rides'}</h4>
        {s.data!.states[k].map(st => <label key={st} className="frow"><span className="grow">{NAMES[st] ?? st}</span>
          <input type="number" min={0} max={10080} style={{ width: 90 }} aria-label={NAMES[st] ?? st} value={lim[k][st] ?? 0} onChange={e => setLim({ ...lim, [k]: { ...lim[k], [st]: Number(e.target.value) || 0 } })} /></label>)}</div>) : <p className="muted" role="status">Loading…</p>}
      <button className="btn mt" disabled={busy} onClick={() => save('/admin/ops/sla', lim, () => { s.reload(); l.reload(); })}>Save time limits</button>
    </Card>
    <Card title={`Running late${l.data ? ` · ${l.data.count}` : ''}`}>
      {l.data && !l.data.late.length ? <p className="muted small">Nothing is over its time limit.</p> : null}
      {l.data?.late.map(x => <div key={x.id} className="frow"><div className="grow"><b>{x.number ?? x.order ?? x.id}</b><small>{x.kind === 'store' ? 'Store' : x.kind === 'ride' ? 'Ride' : 'Shop order'} · {NAMES[x.state] ?? x.state}</small></div><Pill tone="violet">{x.lateMin} min late</Pill></div>)}
    </Card>
  </div>;
}
