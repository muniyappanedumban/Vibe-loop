/* Personal-data breaches (DPDP Act): the Data Protection Board must be told within 72 hours of finding one, and the affected people too. /admin/privacy/breaches (breaches.py).
   Staff tell the Board on its own site; this page keeps the times and the reference. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';
import { istToMs } from '../schedules';
import { WorkLine, useUrgentFirst } from './WorkMeta';

type Breach = { id: string; title: string; detail: string; status: string; dataTypes?: string[]; usersAffected?: number; usersListed: number; usersPending: boolean; usersNotified?: number; usersNotifiedAt?: number;
  discoveredAt: number; boardDueAt: number; boardOverdue: boolean; boardNotifiedAt?: number; boardReference?: string; containedAt?: number; rootCause?: string; timeline: { at: number; by: string; note: string }[] };
const when = (t?: number) => (t ? new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '');
const ids = (s: string) => [...new Set(s.split(/[\s,]+/).filter(Boolean))];

function One({ b, done }: { b: Breach; done: () => void }) {
  const { Card, Pill } = KIT; const [ref, setRef] = useState(''); const [cause, setCause] = useState(b.rootCause ?? ''); const [text, setText] = useState(''); const [more, setMore] = useState(''); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const base = `/admin/privacy/breaches/${encodeURIComponent(b.id)}`;
  const run = async (fn: () => Promise<unknown>, ok: string) => { setBusy(true); setMsg(''); try { await fn(); setMsg(ok); done(); return true; } catch (e) { setMsg((e as Error).message); return false; } finally { setBusy(false); } };
  const patch = (body: Record<string, unknown>, ok: string) => run(() => api(base, { method: 'PATCH', body }), ok);
  const addPeople = () => run(async () => { const l = ids(more); for (let i = 0; i < l.length; i += 20000) await api(base, { method: 'PATCH', body: { addUserIds: l.slice(i, i + 20000) } }); setMore(''); }, 'Added');
  return <Card title={b.title} extra={<Pill tone={b.status === 'resolved' ? 'green' : b.boardOverdue ? 'red' : 'amber'}>{b.status === 'resolved' ? 'Resolved' : b.boardOverdue ? 'Board notice overdue' : 'Open'}</Pill>}>
    {b.status !== 'resolved' ? <WorkLine q="breaches" id={b.id} at={b.discoveredAt} label={b.title} /> : null}{b.detail ? <p>{b.detail}</p> : null}
    <ul className="small"><li>Found {when(b.discoveredAt)}. {b.boardNotifiedAt ? `The Board was told ${when(b.boardNotifiedAt)}${b.boardReference ? `, reference ${b.boardReference}` : ''}.` : `Tell the Board by ${when(b.boardDueAt)}.`}</li>
      <li>{b.usersAffected ?? 0} people affected, {b.usersListed} listed, {b.usersNotified ?? 0} told{b.usersNotifiedAt ? ` (last ${when(b.usersNotifiedAt)})` : ''}. {b.dataTypes?.length ? `Data: ${b.dataTypes.join(', ')}.` : ''}</li>
      <li>{b.containedAt ? `Stopped ${when(b.containedAt)}.` : 'Not stopped yet.'}</li></ul>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    {b.status !== 'resolved' ? <>
      <div className="row">{!b.containedAt ? <button className="btn sm" disabled={busy} onClick={() => patch({ containedAt: Date.now() }, 'Saved successfully.')}>It is stopped now</button> : null}
        {!b.boardNotifiedAt ? <><input aria-label={`Board reference for ${b.title}`} placeholder="Reference from the Board" maxLength={120} value={ref} onChange={e => setRef(e.target.value)} /><button className="btn sm" disabled={busy || ref.trim().length < 3} onClick={() => patch({ boardNotifiedAt: Date.now(), boardReference: ref.trim() }, 'Saved successfully.')}>The Board was told</button></> : null}</div>
      <div className="row mt"><input aria-label={`Cause of ${b.title}`} placeholder="Cause" maxLength={2000} value={cause} onChange={e => setCause(e.target.value)} /><button className="btn sm ghost" disabled={busy || !cause.trim()} onClick={() => patch({ rootCause: cause.trim() }, 'Saved successfully.')}>Save cause</button>
        <button className="btn sm ghost" disabled={busy || !b.boardNotifiedAt || b.usersPending} title={!b.boardNotifiedAt ? 'Tell the Board first' : b.usersPending ? 'Tell the affected people first' : undefined} onClick={() => patch({ status: 'resolved' }, 'Resolved')}>Mark resolved</button></div>
      <textarea className="mt" aria-label={`More affected people for ${b.title}`} rows={2} placeholder="More affected people: ids, one per line" value={more} onChange={e => setMore(e.target.value)} /><button className="btn sm ghost" disabled={busy || !ids(more).length} onClick={addPeople}>Add people</button>
      <textarea className="mt" aria-label={`Notice for ${b.title}`} rows={3} maxLength={1000} placeholder="What happened, what data, what people should do (20 characters or more)" value={text} onChange={e => setText(e.target.value)} />
      <button className="btn sm" disabled={busy || !b.usersPending || text.trim().length < 20} onClick={async () => { let n = 0; if (await run(async () => { n = (await api<{ sentNow: number }>(`${base}/notify-users`, { method: 'POST', body: { message: text.trim() } })).sentNow; }, '')) { setText(''); setMsg(n ? `Sent to ${n}` : 'None of them has an account here. Nothing was sent.'); } }}>Send this notice to everybody not told yet</button>
    </> : b.rootCause ? <p className="small">Cause: {b.rootCause}</p> : null}
    <details className="mt"><summary className="small">History</summary><ul className="small">{b.timeline.map((t, i) => <li key={i}>{when(t.at)} {t.by}: {t.note}</li>)}</ul></details>
  </Card>;
}

const NEW = { title: '', detail: '', found: '', types: '', affected: '' };
export function Breaches() {
  const { Card } = KIT; const first = useUrgentFirst('breaches'); const r = useApi<Breach[]>('/admin/privacy/breaches'); const [f, setF] = useState(NEW); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const open = async () => { setBusy(true); setMsg('');
    try { await api('/admin/privacy/breaches', { method: 'POST', body: { title: f.title.trim(), detail: f.detail.trim(), discoveredAt: istToMs(f.found), dataTypes: f.types.split(',').map(x => x.trim()).filter(Boolean).slice(0, 30), usersAffected: Math.max(0, Math.round(Number(f.affected) || 0)) } }); setF(NEW); r.reload(); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <div className="grid">
    <Card title="Record a breach"><p className="note">Record it as soon as somebody finds it. The Data Protection Board must be told within 72 hours, also when not everything is known yet.</p>
      <div className="row" style={{ flexWrap: 'wrap' }}><input aria-label="What happened" placeholder="What happened" maxLength={200} value={f.title} onChange={e => setF({ ...f, title: e.target.value })} />
        <label className="small">Found (India time) <input type="datetime-local" value={f.found} onChange={e => setF({ ...f, found: e.target.value })} /></label>
        <input aria-label="Kinds of data" placeholder="Data, e.g. email, phone" value={f.types} onChange={e => setF({ ...f, types: e.target.value })} /><input aria-label="How many people" type="number" min={0} placeholder="How many people" value={f.affected} onChange={e => setF({ ...f, affected: e.target.value })} /></div>
      <textarea aria-label="Details" rows={3} maxLength={5000} placeholder="Details" value={f.detail} onChange={e => setF({ ...f, detail: e.target.value })} />
      <button className="btn sm" disabled={busy || f.title.trim().length < 3} onClick={open}>Record</button>{msg ? <p role="alert" className="small">{msg}</p> : null}</Card>
    {r.error ? <Off r={r} /> : !r.data ? <p className="muted">Loading…</p> : !r.data.length ? <p className="muted">No breaches recorded.</p> : first(r.data, b => b.status !== 'resolved' && b.id).map(b => <One key={b.id} b={b} done={r.reload} />)}
  </div>;
}
