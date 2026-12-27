/* Plans, more: a month, three months and a year for one plan, all in one table (planLengths); days to pay late (planGrace); from when people with an older price pay today's (planAgreed). Backend plan_terms.py, all OFF.
   PlanSeats: prices for more people on a plan, step by step (planSeatSteps, OFF). Backend plan_seats.py.
   A length is an ordinary plan with its own price, so approvals, prices by place and refunds are the ones there are. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { ApprovalPending, api, useApi } from '../api';
import { TurnOn } from '../TurnOn';
import { changes, keyOf, rupeesOf, type LenPlan, type Typed } from '../planTerms';
import { draftOf, same, stepsOf, type Draft, type SeatPlan } from '../planSeats';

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

const LEN: Record<string, string> = { month: 'a month', quarter: '3 months', year: 'a year', week: 'a week' }, lenOf = (p: string) => LEN[p] ?? (/^\d+d$/.test(p) ? `${parseInt(p, 10)} days` : p);
export function PlanSeats({ write }: { write: boolean }) {
  const { Card } = KIT; const r = useApi<{ on: boolean; most: number; plans: SeatPlan[] }>('/admin/money/plan-seats'); const [f, setF] = useState<Record<string, Draft>>({}); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const d = r.data; useEffect(() => { if (d) setF(Object.fromEntries(d.plans.map(p => [p.id, draftOf(p)]))); }, [d]);
  if (!d) return null; const off = !write || !d.on || busy, set = (id: string, v: Draft) => setF(o => ({ ...o, [id]: v }));
  const all = d.plans.map(p => { const t = f[p.id] ?? draftOf(p), x = stepsOf(t, p.included, d.most); return { p, t, x, changed: !x.wrong && !same(p, t, x.steps) }; }), wrong = all.find(a => a.x.wrong), send = all.filter(a => a.changed);
  const save = async () => { if (busy) return; setBusy(true); setMsg(''); try { await api('/admin/money/plan-seats', { method: 'PUT', body: { items: send.map(a => ({ planId: a.p.id, kind: a.t.kind, steps: a.x.steps })) } }); setMsg('Saved'); r.reload(); } catch (e) { setMsg(sent(e)); } finally { setBusy(false); } };
  return <Card title="Prices for more people"><p className="small muted">For teams: people pay for each person they add beyond those already in the plan. No step means no more places are sold. Whoever has bought places keeps the steps they bought at.</p>
    {d.on ? null : <TurnOn k="planSeatSteps" title="Prices for more people on a plan" then={r.reload} />}
    {all.map(({ p, t, x }) => <details key={p.id} className="easyrow"><summary><b>{p.name}</b>, {lenOf(p.period)}{p.active ? '' : ', not on sale'} <span className="small muted">{p.included} in the plan{p.steps.length ? `, up to ${p.steps[p.steps.length - 1].to} more` : ', no more places sold'}{p.people ? `. ${p.people} ${p.people === 1 ? 'person has' : 'people have'} bought places` : ''}</span></summary>
      {t.rows.length ? <div className="tablewrap"><table className="tbl"><thead><tr><th>Up to how many more people</th><th>One person, ₹ for {lenOf(p.period)}</th><th>Saved: all together at the end of the step</th><th></th></tr></thead><tbody>
        {t.rows.map((s, i) => { const put = (v: Partial<typeof s>) => set(p.id, { ...t, rows: t.rows.map((y, j) => (j === i ? { ...y, ...v } : y)) }); const was = p.steps[i]; return <tr key={i}>
          <td><input className="narrow" inputMode="numeric" aria-label={`${p.name}, step ${i + 1}, up to how many people`} value={s.to} disabled={off} onChange={e => put({ to: e.target.value })} /></td>
          <td><input className="narrow" inputMode="decimal" aria-label={`${p.name}, step ${i + 1}, price for one person in rupees`} value={s.price} disabled={off} onChange={e => put({ price: e.target.value })} /></td>
          <td>{was ? rs(was.sum) : ''}{was?.drops ? <div className="small muted">The first number of this step costs less than the end of the step before</div> : null}</td>
          <td><button className="btn sm ghost" disabled={off} aria-label={`${p.name}, take step ${i + 1} away`} onClick={() => set(p.id, { ...t, rows: t.rows.filter((_, j) => j !== i) })}>Take away</button></td></tr>; })}</tbody></table></div> : null}
      <div className="row mt"><button className="btn sm ghost" disabled={off || t.rows.length >= 12} onClick={() => set(p.id, { ...t, rows: [...t.rows, { to: '', price: '' }] })}>Add a step</button>
        <select aria-label={`${p.name}, how the steps count`} value={t.kind} disabled={off} onChange={e => set(p.id, { ...t, kind: e.target.value as Draft['kind'] })}><option value="graduated">Each step counts for the people inside it</option><option value="volume">The step reached counts for all of them</option></select></div>
      {x.wrong ? <p className="small" role="alert">{x.wrong}</p> : null}</details>)}
    {d.plans.length ? null : <p className="muted">No plan yet.</p>}
    <div className="row mt"><button className="btn" disabled={off || !!wrong || !send.length} onClick={() => void save()}>{send.length > 1 ? `Save ${send.length} plans` : 'Save'}</button></div>
    {msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
}
