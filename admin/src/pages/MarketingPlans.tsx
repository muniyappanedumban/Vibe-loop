/* R136 item 5: what marketing plans to do, and a record of what was spent. Nothing is paid from here. features.marketingPlans, OFF.
   The server refuses a spend unless the plan is approved and the plan's, the day's and the month's limits have room. Limits start at 0. */
import { ask } from '../Ask';
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, getUser } from '../api';
import { TurnOn } from '../TurnOn';
import { codeWord } from '../plainWords';

type Plan = { id: string; title: string; date: string; channel: string; zone: string; status: string; budgetCap: number; spent: number };
type Caps = { daily: number; monthly: number; spentToday: number; spentThisMonth: number };
const PATH = '/admin/marketing', CHANNELS = ['app', 'email', 'sms', 'social', 'print', 'event', 'other'];
const MOVES: Record<string, [string, string][]> = { draft: [['submit', 'Send for approval']], awaiting: [['approve', 'Approve'], ['return', 'Back to draft']], approved: [['schedule', 'Schedule'], ['pause', 'Pause'], ['done', 'Finished'], ['return', 'Back to draft']],
  scheduled: [['pause', 'Pause'], ['done', 'Finished'], ['return', 'Back to draft']], paused: [['resume', 'Resume'], ['done', 'Finished'], ['return', 'Back to draft']] };
const STATUS: Record<string, string> = { draft: 'Draft', awaiting: 'Waiting for approval', approved: 'Approved', scheduled: 'Scheduled', paused: 'Paused', done: 'Finished' };
const rs = (p: number) => `₹${(p / 100).toLocaleString('en-IN')}`;
/** Rupees as typed → paise; null when it isn't an amount. */
const paise = (s: string) => (/^\d{1,8}(\.\d{1,2})?$/.test(s.trim()) ? Math.round(Number(s) * 100) : null);
const EMPTY = { id: '', title: '', date: '', channel: 'app', zone: '', budget: '' };

export function MarketingPlansPage() {
  const { Card, Pill } = KIT; const top = ['owner', 'super_admin', 'admin'].includes(getUser()?.role ?? '');      // TOP in marketing_plans.py: who approves and sets the limits
  const [plans, setPlans] = useState<Plan[] | null>(null); const [caps, setCaps] = useState<Caps | null>(null); const [off, setOff] = useState(false);
  const [f, setF] = useState(EMPTY); const [lim, setLim] = useState({ daily: '', monthly: '', reason: '' });
  const [sp, setSp] = useState({ plan: '', amount: '', note: '', key: crypto.randomUUID() as string }); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = useCallback(async () => {
    try { const [p, c] = await Promise.all([api<Plan[]>(`${PATH}/plans`), api<Caps>(`${PATH}/caps`)]); setPlans(p); setCaps(c); setOff(false); setLim({ daily: String(c.daily / 100), monthly: String(c.monthly / 100), reason: '' }); }
    catch (e) { if ((e as { status?: number }).status === 404) setOff(true); else setMsg((e as Error).message); } }, []);
  useEffect(() => { load(); }, [load]);
  if (off) return <Card title="Marketing plans"><TurnOn k="marketingPlans" title="Marketing plans" /></Card>;
  if (!plans || !caps) return <Card title="Marketing plans"><p className="muted" role="status">{msg ?? 'Loading…'}</p></Card>;
  const run = async (fn: () => Promise<unknown>, ok: string) => { setBusy(true); setMsg(null); try { await fn(); await load(); setMsg(ok); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const budget = paise(f.budget), spend = paise(sp.amount), daily = paise(lim.daily), monthly = paise(lim.monthly);
  const save = () => run(async () => { await api(`${PATH}/plans${f.id ? `/${encodeURIComponent(f.id)}` : ''}`, { method: f.id ? 'PUT' : 'POST', body: { title: f.title.trim(), date: f.date, channel: f.channel, zone: f.zone.trim(), budgetCap: budget } }); setF(EMPTY); }, 'Saved successfully.');
  const move = async (p: Plan, action: string, label: string) => { const reason = (await ask(`${label}: why?`) ?? '').trim(); if (reason.length >= 3) run(() => api(`${PATH}/plans/${encodeURIComponent(p.id)}/${action}`, { method: 'POST', body: { reason } }), 'Saved successfully.'); };
  // One key per exact spend: pressing again after a lost answer never counts it twice.
  const edit = (x: Partial<typeof sp>) => setSp({ ...sp, ...x, key: crypto.randomUUID() });
  const add = () => run(async () => { await api(`${PATH}/plans/${encodeURIComponent(sp.plan)}/spend`, { method: 'POST', body: { amount: spend, note: sp.note.trim(), key: sp.key } }); edit({ amount: '', note: '' }); }, 'Recorded');
  return <div className="grid">
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <Card title="Plans"><div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>Plan</th><th>Date</th><th>Spent</th><th>State</th><th /></tr></thead><tbody>
      {plans.map(p => <tr key={p.id}><td><b>{p.title}</b><br /><small className="muted">{[p.channel, p.zone].filter(Boolean).join(' · ')}</small></td><td>{p.date}</td><td className="num">{rs(p.spent)} of {rs(p.budgetCap)}</td>
        <td><Pill tone={p.status === 'approved' || p.status === 'scheduled' ? 'mint' : p.status === 'awaiting' ? 'amber' : 'gray'}>{STATUS[p.status] ?? p.status}</Pill></td>
        <td className="r">{p.status === 'draft' ? <button className="btn sm ghost" disabled={busy} onClick={() => setF({ ...p, budget: String(p.budgetCap / 100) })}>Edit</button> : null}
          {(MOVES[p.status] ?? []).filter(([a]) => top || a !== 'approve').map(([a, l]) => <button key={a} className="btn sm ghost" disabled={busy} onClick={() => move(p, a, l)}>{l}</button>)}</td></tr>)}
      {!plans.length ? <tr><td colSpan={5} className="muted small">No plans yet.</td></tr> : null}</tbody></table></div></Card>
    <Card title={f.id ? 'Change the draft' : 'New plan'}><div className="row" style={{ flexWrap: 'wrap' }}>
      <input aria-label="Plan name" placeholder="Name" maxLength={120} value={f.title} onChange={e => setF({ ...f, title: e.target.value })} /><input type="date" aria-label="Plan date" value={f.date} onChange={e => setF({ ...f, date: e.target.value })} />
      <select aria-label="Channel" value={f.channel} onChange={e => setF({ ...f, channel: e.target.value })}>{CHANNELS.map(c => <option key={c} value={c}>{codeWord(c)}</option>)}</select>
      <input aria-label="Zone" placeholder="Zone (optional)" maxLength={60} value={f.zone} onChange={e => setF({ ...f, zone: e.target.value })} /><input aria-label="Budget in rupees" inputMode="decimal" placeholder="Budget, ₹" value={f.budget} onChange={e => setF({ ...f, budget: e.target.value })} />
      <button className="btn sm" disabled={busy || f.title.trim().length < 3 || !f.date || budget === null} onClick={save}>Save</button>{f.id ? <button className="btn sm ghost" onClick={() => setF(EMPTY)}>Cancel</button> : null}</div></Card>
    <Card title="Record a spend"><p className="muted small">This only records it. Nothing is paid from here.</p><div className="row" style={{ flexWrap: 'wrap' }}>
      <select aria-label="Plan" value={sp.plan} onChange={e => edit({ plan: e.target.value })}><option value="">Choose a plan</option>{plans.filter(p => p.status === 'approved' || p.status === 'scheduled').map(p => <option key={p.id} value={p.id}>{p.title}</option>)}</select>
      <input aria-label="Amount in rupees" inputMode="decimal" placeholder="Amount, ₹" value={sp.amount} onChange={e => edit({ amount: e.target.value })} /><input aria-label="What for" placeholder="What for" maxLength={300} value={sp.note} onChange={e => edit({ note: e.target.value })} />
      <button className="btn sm" disabled={busy || !sp.plan || !spend || sp.note.trim().length < 3} onClick={add}>Record</button></div></Card>
    <Card title="Spending limits"><p className="muted small">Today {rs(caps.spentToday)} of {rs(caps.daily)}, this month {rs(caps.spentThisMonth)} of {rs(caps.monthly)}. Only the owner or the platform admin can change these.</p>{top ? <div className="row" style={{ flexWrap: 'wrap' }}>
      <label className="small">A day, ₹ <input inputMode="decimal" value={lim.daily} onChange={e => setLim({ ...lim, daily: e.target.value })} /></label><label className="small">A month, ₹ <input inputMode="decimal" value={lim.monthly} onChange={e => setLim({ ...lim, monthly: e.target.value })} /></label>
      <input aria-label="Reason for the limits" placeholder="Why" maxLength={300} value={lim.reason} onChange={e => setLim({ ...lim, reason: e.target.value })} />
      <button className="btn sm" disabled={busy || daily === null || monthly === null || lim.reason.trim().length < 5} onClick={() => run(() => api(`${PATH}/caps`, { method: 'PUT', body: { daily, monthly, reason: lim.reason.trim() } }), 'Saved successfully.')}>Save limits</button></div> : null}</Card>
  </div>;
}
