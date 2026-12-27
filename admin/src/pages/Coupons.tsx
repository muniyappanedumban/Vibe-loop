/* Coupon codes for plans (features.coupons, OFF). A new code waits for a second person; ending one takes one person. GET/POST/DELETE /admin/money/coupons */
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';
import { FromFile } from './FromFile';
import { dayOf, type Col } from '../tableFile';

type Coupon = { code: string; percent: number; amount: number; plans: string[]; max: number; startAt: number; endAt: number; endedAt: number | null; maxOff?: number; minPrice?: number; firstOnly?: boolean; people?: string[]; text?: string; paid: number; opened: number; by: string };
const day = (ms: number) => new Date(ms).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric' });
const ist = (d: string) => new Date(`${d}T00:00:00+05:30`).getTime();
const EMPTY = { code: '', kind: 'percent', off: '', plans: [] as string[], max: '', from: '', to: '', reason: '', maxOff: '', minPrice: '', firstOnly: false, people: '', text: '' };
/** The extra rules of a code in words. */
export const rules = (c: { maxOff?: number; minPrice?: number; firstOnly?: boolean; people?: string[] }) => [c.maxOff ? `at most ₹${c.maxOff / 100} off` : '', c.minPrice ? `plans from ₹${c.minPrice / 100}` : '', c.firstOnly ? 'first plan only' : '', c.people?.length ? `${c.people.length} chosen people` : ''].filter(Boolean).join(', ');

const whole = (n: string, lo: number, hi: number) => (v: string) => (/^\d+$/.test(v) && Number(v) >= lo && Number(v) <= hi ? null : `${n} is a whole number from ${lo} to ${hi}`);
const COLS: Col[] = [{ key: 'code', name: 'Code', must: true, like: 'NEWYEAR27', bad: v => (/^[A-Za-z0-9]{4,20}$/.test(v) ? null : 'Code has 4 to 20 letters and digits') }, { key: 'percent', name: 'Per cent off', like: '10', bad: whole('Per cent off', 1, 90) },
  { key: 'rs', name: 'Rupees off', like: '', bad: v => (/^\d{1,6}(\.\d{1,2})?$/.test(v) && Number(v) > 0 && Number(v) <= 100_000 ? null : 'Rupees off is an amount up to 1,00,000') }, { key: 'max', name: 'Uses', like: '100', bad: whole('Uses', 1, 1_000_000) },
  { key: 'from', name: 'First day', must: true, like: '2027-01-01', bad: v => (dayOf(v) ? null : 'First day is like 2027-01-31') }, { key: 'to', name: 'Last day', must: true, like: '2027-01-31', bad: v => (dayOf(v) ? null : 'Last day is like 2027-01-31') },
  { key: 'text', name: 'What it is for', like: 'New year offer', bad: v => (v.length > 120 ? 'What it is for has at most 120 letters' : null) }, { key: 'reason', name: 'Reason', must: true, like: 'New year offer for new people', bad: v => (v.length < 5 || v.length > 300 ? 'Reason has 5 to 300 letters' : null) }];
export function Coupons() {
  const { Card, Pill } = KIT;
  const [rows, setRows] = useState<Coupon[] | null>(null); const [plans, setPlans] = useState<{ id: string; name: string }[]>([]); const [f, setF] = useState(EMPTY);
  const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [why, setWhy] = useState<Record<string, string>>({});
  const load = useCallback(async () => { try { setRows(await api<Coupon[]>('/admin/money/coupons')); setPlans(await api<{ id: string; name: string }[]>('/admin/money/plans')); } catch (e) { setMsg((e as Error).message); } }, []);
  useEffect(() => { load(); }, [load]);
  const run = async (go: () => Promise<unknown>, done: string) => { setBusy(true); setMsg(null); try { await go(); setMsg(done); await load(); return true; } catch (e) { setMsg((e as Error).message); return false; } finally { setBusy(false); } };
  const add = async () => { const n = Number(f.off); const ok = await run(() => api('/admin/money/coupons', { method: 'POST', body: { code: f.code, [f.kind]: f.kind === 'percent' ? n : Math.round(n * 100), plans: f.plans, max: Number(f.max) || 0, maxOff: f.kind === 'percent' ? Math.round(Number(f.maxOff) * 100) : 0, minPrice: Math.round(Number(f.minPrice) * 100), firstOnly: f.firstOnly, people: f.people.split(/[\s,]+/).filter(Boolean),
    startAt: ist(f.from), endAt: ist(f.to) + 86_400_000, text: f.text.trim(), reason: f.reason } }), 'Sent. The code works once a second person approves it.'); if (ok) setF(EMPTY); };
  if (!rows) return <Card title="Coupon codes"><p className="muted" role="status">{msg ?? 'Loading…'}</p></Card>;
  const now = Date.now(); const state = (c: Coupon) => c.endedAt ? 'Ended' : now < c.startAt ? 'Not started' : now >= c.endAt ? 'Over' : c.max && c.paid + c.opened >= c.max ? 'Used up' : 'Live';
  return <>
    <Card title="New coupon code">
      <p className="muted small">A code lowers the first period of a plan. Renewals cost the plan’s own price. Each person can use a code once. People see codes only while “coupons” is on in Switch desk.</p>
      {msg ? <p className="small" role="status">{msg}</p> : null}
      <form onSubmit={e => { e.preventDefault(); add(); }}>
        <div className="row" style={{ flexWrap: 'wrap' }}>
          <label className="small">Code <input value={f.code} onChange={e => setF({ ...f, code: e.target.value.toUpperCase() })} pattern="[A-Z0-9]{4,20}" title="4 to 20 letters and digits" maxLength={20} required /></label>
          <label className="small">Off <input type="number" min={1} max={f.kind === 'percent' ? 90 : 100000} step={f.kind === 'percent' ? 1 : 0.01} value={f.off} onChange={e => setF({ ...f, off: e.target.value })} required /></label>
          <select aria-label="Percent or rupees" value={f.kind} onChange={e => setF({ ...f, kind: e.target.value })}><option value="percent">percent</option><option value="amount">rupees</option></select>
          <label className="small">Uses (empty = no limit) <input type="number" min={1} value={f.max} onChange={e => setF({ ...f, max: e.target.value })} /></label>
          <label className="small">From <input type="date" value={f.from} onChange={e => setF({ ...f, from: e.target.value })} required /></label>
          <label className="small">Last day <input type="date" min={f.from} value={f.to} onChange={e => setF({ ...f, to: e.target.value })} required /></label></div>
        <div className="row" style={{ flexWrap: 'wrap' }}>
          {f.kind === 'percent' ? <label className="small">At most, rupees off (empty = no limit) <input type="number" min={1} max={100000} value={f.maxOff} onChange={e => setF({ ...f, maxOff: e.target.value })} /></label> : null}
          <label className="small">Plans from, rupees (empty = any) <input type="number" min={1} max={100000} value={f.minPrice} onChange={e => setF({ ...f, minPrice: e.target.value })} /></label>
          <label className="small"><input type="checkbox" checked={f.firstOnly} onChange={e => setF({ ...f, firstOnly: e.target.checked })} /> Only a person’s first plan</label>
          <label className="small">What it is for, people see this <input value={f.text} maxLength={120} onChange={e => setF({ ...f, text: e.target.value })} /></label>
          <label className="small">Only these usernames (empty = everybody) <input value={f.people} onChange={e => setF({ ...f, people: e.target.value })} /></label></div>
        <fieldset className="small"><legend>Plans (none ticked = all)</legend>{plans.map(p => <label key={p.id} style={{ marginRight: 12 }}><input type="checkbox" checked={f.plans.includes(p.id)} onChange={e => setF({ ...f, plans: e.target.checked ? [...f.plans, p.id] : f.plans.filter(x => x !== p.id) })} /> {p.name}</label>)}</fieldset>
        <div className="row"><input className="grow" aria-label="Reason" placeholder="Reason" minLength={5} maxLength={300} value={f.reason} onChange={e => setF({ ...f, reason: e.target.value })} required /><button className="btn sm prism" disabled={busy}>Send for approval</button></div>
      </form>
      <FromFile what="coupon codes" verb="Ask for" cols={COLS} one={v => v.code} name={v => `${v.code.toUpperCase()}: ${v.percent ? `${v.percent}%` : `₹${v.rs}`} off, ${dayOf(v.from)} to ${dayOf(v.to)}`} note="For all plans. Each code works once a second person approves it."
        check={v => (!v.percent === !v.rs ? 'Give a per cent or rupees, one of the two' : dayOf(v.from)! > dayOf(v.to)! ? 'The last day is before the first' : rows.some(c => c.code === v.code.toUpperCase()) ? 'This code is there already' : null)}
        send={v => api('/admin/money/coupons', { method: 'POST', body: { code: v.code.toUpperCase(), ...(v.percent ? { percent: Number(v.percent) } : { amount: Math.round(Number(v.rs) * 100) }), max: Number(v.max) || 0, startAt: ist(dayOf(v.from)!), endAt: ist(dayOf(v.to)!) + 86_400_000, text: v.text, reason: v.reason } })} done={load} />
    </Card>
    <Card title="Coupon codes"><p className="small">Ending a code stops new uses at once. Someone who has already opened a payment page with it can still pay at that price for up to a day.</p>{!rows.length ? <p className="muted">No codes yet.</p> : <div style={{ overflowX: 'auto' }}><table>
      <thead><tr><th>Code</th><th>Off</th><th>Plans</th><th>When</th><th className="num">Paid</th><th className="num">In checkout</th><th>State</th><th></th></tr></thead>
      <tbody>{rows.map(c => <tr key={c.code}><td className="mono">{c.code}</td><td>{c.percent ? `${c.percent}%` : `₹${c.amount / 100}`}<div className="muted small">{rules(c)}</div>{c.text ? <div className="small">{c.text}</div> : null}</td><td>{c.plans.map(i => plans.find(p => p.id === i)?.name ?? i).join(', ') || 'All'}</td><td>{day(c.startAt)} to {day(c.endAt - 1)}</td>
        <td className="num">{c.paid}{c.max ? ` of ${c.max}` : ''}</td><td className="num">{c.opened}</td><td><Pill tone={state(c) === 'Live' ? 'green' : 'gray'}>{state(c)}</Pill></td>
        <td>{c.endedAt ? null : <div className="row"><input aria-label={`Why ${c.code} ends`} placeholder="Reason" value={why[c.code] ?? ''} onChange={e => setWhy({ ...why, [c.code]: e.target.value })} />
          <button className="btn sm danger" disabled={busy || (why[c.code] ?? '').trim().length < 5} onClick={() => run(() => api(`/admin/money/coupons/${c.code}?reason=${encodeURIComponent(why[c.code])}`, { method: 'DELETE' }), `${c.code} has ended`)}>End</button></div>}</td></tr>)}</tbody></table></div>}
    </Card></>;
}
