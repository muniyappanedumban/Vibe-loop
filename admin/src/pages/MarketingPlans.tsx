/* Marketing plans (R136 item 5, backend/app/marketing_plans.py; features.marketingPlans OFF): what to do, who approved it, and what was spent.
   Nothing is paid from here: a spend is a record. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi, getUser } from '../api';

type Plan = { id: string; title: string; date: string; channel: string; zone: string; status: string; budgetCap: number; spent: number; by: string };
type Caps = { daily: number; monthly: number; spentToday: number; spentThisMonth: number };
const CHANNELS = { app: 'In the app', email: 'Email', sms: 'SMS', social: 'Social media', print: 'Print', event: 'Event', other: 'Other' } as Record<string, string>;
const STATUS = { draft: 'Draft', awaiting: 'Waiting for approval', approved: 'Approved', scheduled: 'Scheduled', paused: 'Paused', done: 'Done' } as Record<string, string>;
// as MOVES in marketing_plans.py
const MOVES: Record<string, [string, string][]> = { draft: [['submit', 'Ask for approval']], awaiting: [['approve', 'Approve'], ['return', 'Back to draft']], approved: [['schedule', 'Schedule'], ['pause', 'Pause'], ['done', 'Done'], ['return', 'Back to draft']],
  scheduled: [['pause', 'Pause'], ['done', 'Done'], ['return', 'Back to draft']], paused: [['resume', 'Resume'], ['done', 'Done'], ['return', 'Back to draft']] };
const inr = (p: number) => `₹${(p / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
const paise = (s: string) => /^\d+(\.\d{1,2})?$/.test(s.trim()) ? Math.round(Number(s) * 100) : null;
const day = (d: string) => d.split('-').reverse().join('-');
const blank = { id: '', title: '', date: '', channel: 'app', zone: '', budget: '' };
const newKey = () => crypto.randomUUID();

export function MarketingPlans() {
  const { Card, Pill } = KIT; const top = ['owner', 'super_admin', 'admin'].includes(getUser()?.role ?? '');
  const plans = useApi<Plan[]>('/admin/marketing/plans'); const caps = useApi<Caps>('/admin/marketing/caps');
  const [f, setF] = useState(blank); const [why, setWhy] = useState<Record<string, string>>({}); const [sp, setSp] = useState<{ id: string; amount: string; note: string; key: string } | null>(null);
  const [lim, setLim] = useState<{ daily: string; monthly: string; reason: string } | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  const run = async (fn: () => Promise<unknown>, done: string) => { if (busy) return; setBusy(true); setMsg(null); try { await fn(); setMsg(done); plans.reload(); caps.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const budget = paise(f.budget); const okPlan = f.title.trim().length >= 3 && !!f.date && budget !== null;
  const save = () => run(() => api(`/admin/marketing/plans${f.id ? `/${f.id}` : ''}`, { method: f.id ? 'PUT' : 'POST', body: { title: f.title.trim(), date: f.date, channel: f.channel, zone: f.zone.trim(), budgetCap: budget } }).then(() => setF(blank)), 'Saved');
  return <div className="grid">
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <Card title="Spending limits">
      {caps.error ? <p className="muted">{caps.error}</p> : !caps.data ? <p className="muted">Loading…</p> : <>
        <p>Today: {inr(caps.data.spentToday)} of {inr(caps.data.daily)} · This month: {inr(caps.data.spentThisMonth)} of {inr(caps.data.monthly)}</p>
        {!top ? null : !lim ? <button className="btn sm ghost" onClick={() => setLim({ daily: String(caps.data!.daily / 100), monthly: String(caps.data!.monthly / 100), reason: '' })}>Change the limits</button> : <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
          <input aria-label="Limit per day, in rupees" placeholder="₹ per day" value={lim.daily} onChange={e => setLim({ ...lim, daily: e.target.value })} /><input aria-label="Limit per month, in rupees" placeholder="₹ per month" value={lim.monthly} onChange={e => setLim({ ...lim, monthly: e.target.value })} />
          <input aria-label="Reason" placeholder="Reason" value={lim.reason} onChange={e => setLim({ ...lim, reason: e.target.value })} />
          <button className="btn sm prism" disabled={busy || paise(lim.daily) === null || paise(lim.monthly) === null || lim.reason.trim().length < 5} onClick={() => run(() => api('/admin/marketing/caps', { method: 'PUT', body: { daily: paise(lim.daily), monthly: paise(lim.monthly), reason: lim.reason.trim() } }).then(() => setLim(null)), 'Limits saved')}>Save</button>
          <button className="btn sm ghost" onClick={() => setLim(null)}>Cancel</button></div>}
      </>}
    </Card>
    <Card title={f.id ? 'Change the plan' : 'New plan'}>
      <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
        <input aria-label="What to do" placeholder="What to do" maxLength={120} value={f.title} onChange={e => setF({ ...f, title: e.target.value })} /><input aria-label="Date" type="date" value={f.date} onChange={e => setF({ ...f, date: e.target.value })} />
        <select aria-label="Channel" value={f.channel} onChange={e => setF({ ...f, channel: e.target.value })}>{Object.entries(CHANNELS).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
        <input aria-label="Area" placeholder="Area (optional)" maxLength={60} value={f.zone} onChange={e => setF({ ...f, zone: e.target.value })} /><input aria-label="Budget, in rupees" placeholder="Budget ₹" value={f.budget} onChange={e => setF({ ...f, budget: e.target.value })} />
        <button className="btn sm prism" disabled={busy || !okPlan} onClick={save}>Save</button>{f.id ? <button className="btn sm ghost" onClick={() => setF(blank)}>Cancel</button> : null}
      </div>
    </Card>
    <Card title="Plans">
      {plans.error ? <p className="muted">{plans.error}</p> : !plans.data ? <p className="muted">Loading…</p> : !plans.data.length ? <p className="muted">No plans yet.</p> : <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>Plan</th><th>Date</th><th>Spent</th><th>Status</th><th /></tr></thead><tbody>
        {plans.data.map(p => { const r = (why[p.id] ?? '').trim(); return <tr key={p.id}>
          <td><b>{p.title}</b><div className="small muted">{[CHANNELS[p.channel] ?? p.channel, p.zone].filter(Boolean).join(' · ')}</div></td><td>{day(p.date)}</td><td>{inr(p.spent)} of {inr(p.budgetCap)}</td>
          <td><Pill tone={['approved', 'scheduled'].includes(p.status) ? 'green' : p.status === 'awaiting' ? 'amber' : ''}>{STATUS[p.status] ?? p.status}</Pill></td>
          <td>{MOVES[p.status] ? <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
            <input aria-label={`Reason: ${p.title}`} placeholder="Reason" maxLength={300} value={why[p.id] ?? ''} onChange={e => setWhy(w => ({ ...w, [p.id]: e.target.value }))} />
            {MOVES[p.status].filter(([k]) => k !== 'approve' || top).map(([k, l]) => <button key={k} className={`btn sm ${k === 'approve' ? 'prism' : 'ghost'}`} disabled={busy || r.length < 3} title={r.length < 3 ? 'Write a reason first' : undefined} onClick={() => run(() => api(`/admin/marketing/plans/${p.id}/${k}`, { method: 'POST', body: { reason: r } }).then(() => setWhy(w => ({ ...w, [p.id]: '' }))), 'Saved')}>{l}</button>)}
            {p.status === 'draft' ? <button className="btn sm ghost" onClick={() => setF({ id: p.id, title: p.title, date: p.date, channel: p.channel, zone: p.zone, budget: String(p.budgetCap / 100) })}>Change</button> : null}
            {['approved', 'scheduled'].includes(p.status) ? <button className="btn sm ghost" onClick={() => setSp(sp?.id === p.id ? null : { id: p.id, amount: '', note: '', key: newKey() })}>Record spending</button> : null}
          </div> : null}
          {sp?.id === p.id ? <div className="row mt" style={{ gap: 6, flexWrap: 'wrap' }}>
            <input aria-label="Amount, in rupees" placeholder="₹" value={sp.amount} onChange={e => setSp({ ...sp, amount: e.target.value, key: newKey() })} /><input aria-label="What it was for" placeholder="What it was for" maxLength={300} value={sp.note} onChange={e => setSp({ ...sp, note: e.target.value })} />
            <button className="btn sm prism" disabled={busy || (paise(sp.amount) ?? 0) < 100 || sp.note.trim().length < 3} onClick={() => run(() => api(`/admin/marketing/plans/${p.id}/spend`, { method: 'POST', body: { amount: paise(sp.amount), note: sp.note.trim(), key: sp.key } }).then(() => setSp(null)), 'Spending recorded')}>Save</button></div> : null}</td>
        </tr>; })}</tbody></table></div>}
    </Card>
  </div>;
}
