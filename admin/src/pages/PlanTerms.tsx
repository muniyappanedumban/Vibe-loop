/* Plans, more: a month, three months and a year for one plan, all in one table (planLengths); days to pay late (planGrace); from when people with an older price pay today's (planAgreed). Backend plan_terms.py, all OFF.
   A length is an ordinary plan with its own price, so approvals, prices by place and refunds are the ones there are. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { ApprovalPending, api, useApi } from '../api';
import { TurnOn } from '../TurnOn';
import { changes, keyOf, rupeesOf, type LenPlan, type Typed } from '../planTerms';

type Moves = { on: boolean; notice: number; plans: { id: string; name: string; period: string; price: number | null; people: number; lowest: number | null; highest: number | null; from: number | null; told: boolean }[] };
const rs = (n: number | null) => (n == null ? 'no price' : `₹${(n / 100).toLocaleString('en-IN')}`), day = (n: number) => new Date(n).toLocaleDateString('en-IN', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'Asia/Kolkata' });
const sent = (e: unknown) => (e instanceof ApprovalPending ? 'Sent. A second person must approve it in Approvals, then it counts.' : (e as Error).message);

export function PlanLengths({ write }: { write: boolean }) {
  const { Card, Toggle } = KIT; const r = useApi<{ on: boolean; graceOn: boolean; plans: LenPlan[] }>('/admin/money/plan-lengths'); const [f, setF] = useState<Typed>({}); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const d = r.data; useEffect(() => { if (d) setF(Object.fromEntries(d.plans.flatMap(p => p.lengths.map(l => [keyOf(p, l), { price: rupeesOf(l.price), active: l.active }])))); }, [d]);
  if (!d) return null; const x = changes(d.plans, f), set = (k: string, v: Partial<Typed[string]>) => setF(o => ({ ...o, [k]: { ...o[k], ...v } }));
  const run = async (go: () => Promise<unknown>) => { if (busy) return; setBusy(true); setMsg(''); try { await go(); setMsg('Saved'); r.reload(); } catch (e) { setMsg(sent(e)); } finally { setBusy(false); } };
  const late = (p: LenPlan, v: string) => { const n = v.trim() ? Math.round(Number(v)) : null; if (n === p.graceDays) return; if (n !== null && !(n >= 0 && n <= 30)) { setMsg('Days to pay late: 0 to 30, or empty'); return; }
    void run(async () => { const at = `/admin/money/plans/${encodeURIComponent(p.id)}/meta`; await api(at, { method: 'PUT', body: { ...await api<object>(at), graceDays: n } }); }); };
  return <Card title="A month, 3 months and a year"><p className="small muted">One plan, up to three prices. People choose the length on one card. An empty price means it isn’t sold. What a plan opens is set above and holds for all its lengths.</p>
    {d.on ? null : <TurnOn k="planLengths" title="Plans by month, 3 months or year" then={r.reload} />}
    {d.plans.length ? <div className="tablewrap"><table className="tbl"><thead><tr><th>Plan</th>{d.plans[0].lengths.map(l => <th key={l.length}>{l.name}, ₹</th>)}{d.graceOn ? <th>Days to pay late</th> : null}</tr></thead><tbody>
      {d.plans.map(p => <tr key={p.id}><td><b>{p.name}</b>{p.active ? null : <div className="small muted">Not on sale</div>}</td>{p.lengths.map(l => { const k = keyOf(p, l), t = f[k] ?? { price: '', active: false }; return <td key={k}><div className="row">
        <input className="narrow" inputMode="decimal" placeholder="Price" aria-label={`${p.name}, ${l.name}, price in rupees`} value={t.price} disabled={!write || !d.on || busy} onChange={e => set(k, { price: e.target.value })} />
        <Toggle label={`${p.name}, ${l.name}, on sale`} on={t.active} disabled={!write || !d.on || busy} onClick={() => set(k, { active: !t.active })} /></div>{l.people ? <div className="small muted">{l.people} have it</div> : null}</td>; })}
        {d.graceOn ? <td><input key={String(p.graceDays)} className="narrow" inputMode="numeric" placeholder="As all" aria-label={`${p.name}, days to pay late`} defaultValue={p.graceDays ?? ''} disabled={!write || busy} onBlur={e => late(p, e.target.value)} /></td> : null}</tr>)}</tbody></table></div>
      : <p className="muted">No plan for a month, 3 months or a year yet.</p>}
    {x.wrong ? <p className="small" role="alert">{x.wrong}</p> : null}
    <div className="row mt"><button className="btn" disabled={!write || !d.on || busy || !!x.wrong || !x.items.length} onClick={() => void run(() => api('/admin/money/plan-lengths', { method: 'PUT', body: { items: x.items } }))}>{x.items.length > 1 ? `Save ${x.items.length} changes` : 'Save'}</button></div>
    {msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
}

export function PlanMoves({ write }: { write: boolean }) {
  const { Card } = KIT; const r = useApi<Moves>('/admin/money/plan-moves'); const [at, setAt] = useState<string | null>(null); const [when, setWhen] = useState(''); const [why, setWhy] = useState(''); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const d = r.data; if (!d) return null; const first = new Date(Date.now() + (d.notice + 2) * 86_400_000).toISOString().slice(0, 10);
  const run = async (go: () => Promise<unknown>, done: string) => { if (busy) return; setBusy(true); setMsg(''); try { await go(); setMsg(done); setAt(null); setWhy(''); r.reload(); } catch (e) { setMsg(sent(e)); } finally { setBusy(false); } };
  return <Card title="People with an older price"><p className="small muted">Whoever has a plan keeps the price that was agreed. To end that, name a day: people are told {d.notice} days before, a second person says yes, and it counts from their next payment after that day.</p>
    {d.on ? null : <TurnOn k="planAgreed" title="Keep the agreed plan price" then={r.reload} />}
    {d.on ? d.plans.filter(p => p.people).map(p => <div key={p.id} className="easyrow"><div><b>{p.name}</b><div className="easyline">{p.people} {p.people === 1 ? 'person' : 'people'}, agreed {p.lowest === p.highest ? rs(p.lowest) : `${rs(p.lowest)} to ${rs(p.highest)}`}, today {rs(p.price)}.{p.from ? ` Today's price for everybody from ${day(p.from)}${p.told ? ', all told' : ', people are being told'}.` : ''}</div>
      {at === p.id ? <div className="row mt"><input type="date" aria-label={`First day of today's price, ${p.name}`} min={first} value={when} onChange={e => setWhen(e.target.value)} /><input aria-label="Why" placeholder="Why" maxLength={300} value={why} onChange={e => setWhy(e.target.value)} />
        <button className="btn sm" disabled={busy || !when || why.trim().length < 5} onClick={() => void run(() => api(`/admin/money/plan-moves/${encodeURIComponent(p.id)}`, { method: 'PUT', body: { day: when, reason: why.trim() } }), 'Saved')}>Ask for it</button><button className="btn sm ghost" onClick={() => setAt(null)}>Back</button></div> : null}</div>
      {write && at !== p.id ? p.from ? <button className="btn sm ghost" disabled={busy} onClick={() => void run(() => api(`/admin/money/plan-moves/${encodeURIComponent(p.id)}`, { method: 'DELETE' }), 'Everybody keeps the agreed price')}>Keep the agreed price</button> : <button className="btn sm ghost" onClick={() => { setAt(p.id); setWhen(''); }}>Name a day</button> : null}</div>) : null}
    {d.on && !d.plans.some(p => p.people) ? <p className="muted">Nobody has an agreed price yet. It is written down with the next payment for a plan.</p> : null}
    {msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
}
