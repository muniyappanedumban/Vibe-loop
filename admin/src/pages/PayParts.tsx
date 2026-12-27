/* Pay in parts (payParts, OFF): staff type the numbers for each kind; empty = not offered. No credit and no interest: what is bought opens when all is paid. Backend pay_parts.py. */
import { useState } from 'react';
import { KIT } from '../App';
import { ApprovalPending, api, useApi } from '../api';
import { TurnOn } from '../TurnOn';
import { FIELDS, partsBody, typedRule, type Rule } from '../payParts';

type Open = { id: string; handle: string | null; what: string; total: number; paid: number; left: number; next: { n: number; amount: number; due: number } | null };
type Data = { on: boolean; kinds: { kind: string; name: string; rule: Rule | null }[]; open: Open[] };
const rs = (n: number) => `₹${(n / 100).toLocaleString('en-IN')}`, day = (n: number) => new Date(n).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'Asia/Kolkata' });

export function PayInParts({ write }: { write: boolean }) {
  const { Card } = KIT; const r = useApi<Data>('/admin/money/parts'); const [at, setAt] = useState<string | null>(null); const [t, setT] = useState<Record<string, string>>({}); const [why, setWhy] = useState(''); const [end, setEnd] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const d = r.data; if (!d) return null; const b = partsBody(t);
  const run = async (go: () => Promise<unknown>, done: string) => { if (busy) return; setBusy(true); setMsg(''); try { await go(); setMsg(done); setAt(null); setEnd(null); setWhy(''); r.reload(); } catch (e) { setMsg(e instanceof ApprovalPending ? 'Sent. A second person must approve it in Approvals, then it counts.' : (e as Error).message); } finally { setBusy(false); } };
  const put = (kind: string, body: object, done: string) => void run(() => api(`/admin/money/parts/${kind}`, { method: 'PUT', body: { ...body, reason: why.trim() } }), done);
  return <Card title="Pay in parts"><p className="small muted">People pay a dear thing in parts and begin each one themselves. It opens when all is paid. No credit and no interest. A part that is too late: the order ends and everything goes back.</p>
    {d.on ? null : <TurnOn k="payParts" title="Pay in parts" then={r.reload} />}
    {d.kinds.map(k => <div key={k.kind} className="easyrow"><div><b>{k.name}</b><div className="easyline">{k.rule ? `From ${rs(k.rule.least)}: ${k.rule.count} parts, ${k.rule.first}% first, then every ${k.rule.days} days. Ends ${k.rule.wait} days after a missed day` : 'Not offered'}</div>
      {at === k.kind ? <><div className="row mt">{FIELDS.map(f => <label key={f.key} className="small">{f.label}<input className="narrow" inputMode="decimal" value={t[f.key] ?? ''} disabled={busy} onChange={e => setT(o => ({ ...o, [f.key]: e.target.value }))} /></label>)}</div>
        {b.wrong ? <p className="small" role="alert">{b.wrong}</p> : null}
        <div className="row mt"><input aria-label="Why" placeholder="Why" maxLength={300} value={why} onChange={e => setWhy(e.target.value)} /><button className="btn sm" disabled={busy || !b.body || why.trim().length < 5} onClick={() => put(k.kind, { on: true, ...b.body }, 'Saved')}>Save</button>
          {k.rule ? <button className="btn sm ghost" disabled={busy || why.trim().length < 5} onClick={() => put(k.kind, { on: false, ...k.rule }, 'Not offered any more. What was begun goes on')}>Stop offering it</button> : null}</div></> : null}</div>
      {write ? <button className="btn sm ghost" disabled={busy} onClick={() => { setAt(at === k.kind ? null : k.kind); setT(typedRule(k.rule)); setWhy(''); }}>{at === k.kind ? 'Close' : k.rule ? 'Change' : 'Set up'}</button> : null}</div>)}
    {d.open.length ? <><h4>Running now</h4>{d.open.map(o => <div key={o.id} className="easyrow"><div><b>@{o.handle ?? 'gone'}</b> {o.what}<div className="easyline">{rs(o.paid)} of {rs(o.total)} paid{o.next ? `, next ${rs(o.next.amount)} by ${day(o.next.due)}` : ''}</div>
      {end === o.id ? <div className="row mt"><input aria-label="Why it ends" placeholder="Why" maxLength={200} value={why} onChange={e => setWhy(e.target.value)} /><button className="btn sm danger" disabled={busy || why.trim().length < 5} onClick={() => void run(() => api(`/admin/money/parts/${encodeURIComponent(o.id)}/stop`, { method: 'POST', body: { reason: why.trim() } }), 'Ended. What was paid is on the Refunds page')}>End it and give all back</button></div> : null}</div>
      {write ? <button className="btn sm ghost" disabled={busy} onClick={() => { setEnd(end === o.id ? null : o.id); setWhy(''); }}>{end === o.id ? 'Close' : 'End it'}</button> : null}</div>)}</> : null}
    {msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
}
