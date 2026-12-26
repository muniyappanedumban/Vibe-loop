/* Approvals inbox (#80): maker-checker for money actions. A second finance staff member approves or rejects what someone
   else requested (refunds, payouts, adjustments, commission rules, credit lines, tax settings). You can't approve your
   own request — you can only cancel it. GET/POST /admin/approvals/requests… */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';
import { SendConfirm } from './PayoutSend';
import { ApprovalRules } from './ApprovalRules';
import { codeWord } from '../plainWords';
import { WorkLine, useUrgentFirst } from './WorkMeta';

type Req = { id: string; action: string; target: string; payload: unknown; amount: number | null; summary: string; status: string;
  requestedBy: string; decidedBy: string | null; note: string; result: unknown; at: number; decidedAt: number | null; mine: boolean; look?: string; stuck?: boolean };
const when = (t?: number | null) => (t ? new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata',  day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '—');
const inr = (n: number | null) => (n == null ? '—' : `₹${(n / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`);
const ACTION: Record<string, string> = { refund: 'Refund', payout: 'Payout', payout_paid: 'Send payout', adjustment: 'Ledger adjustment', commission: 'Commission rule', credit_line: 'Credit line', tax: 'Tax settings', policy: 'Safety policy change', publish: 'Goes out to many people', hold_end: 'End of a payout hold', fee: 'Fees and money switches', settings: 'Approval settings' };

// vibeloop9: a few requests ride on the 'policy' action but aren't safety rules; their target names them
const TARGET: Record<string, string> = { 'coupons.add': 'Plan coupon code', 'coupons.ad_add': 'Ad credit code', 'maker.rules': 'Design and Story maker price' };

export function Approvals() {
  const { Card, Pill } = KIT; const change = useUrgentFirst('approvals'), post = useUrgentFirst('publish'), setting = useUrgentFirst('settings');
  const queue = (r: Req) => (r.action === 'publish' ? 'publish' : r.target === 'config.layer' ? 'settings' : 'approvals');      // the same marks as on the page of that queue
  const mine = (q: string) => (r: Req) => r.status === 'pending' && queue(r) === q && r.id, first = (l: Req[]) => change(post(setting(l, mine('settings')), mine('publish')), mine('approvals'));
  const [status, setTab] = useState<'pending' | 'executing' | 'unclear' | 'executed' | 'failed' | 'rejected' | 'expired' | 'closed'>('pending');
  const list = useApi<Req[]>(`/admin/approvals/requests?status=${status}`);
  const [ok, setOk] = useState<Record<string, boolean>>({}); const [round, setRound] = useState(0);   // round: every attempt asks for the typing again
  const setStatus = (x: typeof status) => { setTab(x); setOk({}); setRound(n => n + 1); };   // another list: nothing typed before counts
  const need = useApi<{ stuck: number; unclear: number }>('/admin/approvals/attention');
  const [notes, setNotes] = useState<Record<string, string>>({}); const [busy, setBusy] = useState<string | null>(null); const [msg, setMsg] = useState<string | null>(null);
  const act = async (r: Req, what: 'approve' | 'reject' | 'cancel' | 'close') => {
    setBusy(r.id); setMsg(null);
    try { const body = what === 'cancel' ? undefined : { note: notes[r.id] ?? '' };
      const x = await (what === 'approve' ? api<Req>(`/admin/approvals/requests/${r.id}/approve`, { method: 'POST', body }) : what === 'reject' ? api<Req>(`/admin/approvals/requests/${r.id}/reject`, { method: 'POST', body }) : what === 'cancel' ? api<Req>(`/admin/approvals/requests/${r.id}/cancel`, { method: 'POST', body }) : api<Req>(`/admin/approvals/requests/${r.id}/close`, { method: 'POST', body })); setMsg(`${ACTION[r.action] ?? r.action}: ${what === 'approve' ? (x.status === 'executed' ? 'approved and carried out' : x.status === 'failed' ? 'approved, but it was refused and nothing was done. See Failed' : x.status === 'unclear' ? 'approved, but there is no clear result: it may or may not have been done. See Unclear before asking again' : `approved; it is now ${x.status}`) + (x.result && (x.result as { error?: string }).error ? `. ${(x.result as { error?: string }).error}` : '') : what === 'reject' ? 'rejected' : what === 'close' ? 'Closed. Closing carried nothing out; what happened before stays as you noted it.' : 'cancelled'}`); list.reload(); need.reload(); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(null); setOk({}); setRound(n => n + 1); }
  };
  return (
    <div className="grid">
      <Card title="Approvals" extra={<div className="row">{(['pending', 'executing', 'unclear', 'executed', 'failed', 'rejected', 'expired', 'closed'] as const).map(s => <button key={s} className={'btn sm ' + (status === s ? 'prism' : 'ghost')} aria-pressed={status === s} onClick={() => setStatus(s)}>{codeWord(s)}</button>)}</div>}>
        <p className="muted small">Money actions above the thresholds need a second person. Approving carries the action out immediately; your own requests can only be cancelled.</p>
        {msg ? <p className="small">{msg}</p> : null}
        {need.data && need.data.stuck + need.data.unclear > 0 ? <div className="banner" role="alert">{need.data.stuck + need.data.unclear} approved {need.data.stuck + need.data.unclear === 1 ? 'action needs' : 'actions need'} checking: <button className="btn sm ghost" onClick={() => setStatus('executing')}>never finished {need.data.stuck}</button> <button className="btn sm ghost" onClick={() => setStatus('unclear')}>no clear result {need.data.unclear}</button></div> : null}
        {list.error ? <Off r={list} /> : list.loading && !list.data ? <p className="muted">Loading…</p> : !list.data?.length ? <p className="muted">Nothing {status}.</p> : (
          <table className="mt stack"><thead><tr><th>Action</th><th>What</th><th>Amount</th><th>Requested</th><th>Status</th><th /></tr></thead>
            <tbody>{first(list.data).map(r => (
              <tr key={r.id}>
                <td><b>{TARGET[r.target] ?? ACTION[r.action] ?? r.action}</b><div className="small muted"><code>{r.target}</code></div>{r.status === 'pending' ? <WorkLine q={queue(r)} id={r.id} at={r.at} label={r.summary} /> : null}</td>
                <td style={{ maxWidth: 320 }}>{r.summary}{r.result && Object.keys(r.result as object).length ? <div className="small muted">{Object.entries(r.result as Record<string, unknown>).map(([k, v]) => `${k}: ${typeof v === 'string' ? v : JSON.stringify(v)}`).join(' · ').slice(0, 400)}</div> : null}</td>
                <td data-l="Amount">{inr(r.amount)}</td>
                <td className="small" data-l="Requested">{r.requestedBy}{r.mine ? ' (you)' : ''}<br />{when(r.at)}</td>
                <td><Pill tone={r.status === 'executed' ? 'green' : r.status === 'pending' || (r.status === 'executing' && !r.stuck) ? 'amber' : 'red'}>{r.status}</Pill>{r.decidedBy ? <div className="small muted">{r.decidedBy} · {when(r.decidedAt)}{r.note ? ` · ${r.note}` : ''}</div> : null}</td>
                <td>{r.status === 'executing' && !r.stuck ? 'Being carried out now.' : r.status === 'executing' || r.status === 'unclear' ? <div className="small">{r.status === 'executing' ? `Approved ${Math.floor((Date.now() - (r.decidedAt ?? r.at)) / 60_000)} min ago and never finished: the server stopped in between.` : 'It gave no clear result.'} It may or may not have been done. Check: {r.look} Ask again only if it wasn’t done.
                  {r.mine && r.action !== 'policy' ? <div>You asked for it, so another finance staff member closes it.</div> : <div className="row"><input aria-label={`What you found for ${r.id}`} placeholder="What you found (10 letters or more)" value={notes[r.id] ?? ''} onChange={e => setNotes(n => ({ ...n, [r.id]: e.target.value }))} /><button className="btn sm ghost" disabled={busy === r.id || (notes[r.id] ?? '').trim().length < 10} onClick={() => act(r, 'close')}>Checked: close it</button></div>}</div> : r.status !== 'pending' ? null : r.mine ? (
                  <button className="btn sm ghost" disabled={busy === r.id} onClick={() => act(r, 'cancel')}>Cancel my request</button>
                ) : (
                  <div className="row" style={{ gap: 6, alignItems: 'center' }}>
                    <input aria-label={`Note for ${r.id}`} placeholder="Note (needed to reject)" value={notes[r.id] ?? ''} onChange={e => setNotes(n => ({ ...n, [r.id]: e.target.value }))} style={{ minWidth: 170 }} />
                    {r.target === 'payout.send' ? <SendConfirm key={`${r.id}:${round}`} pid={String((r.payload as { pid?: string })?.pid ?? '')} provider={String((r.payload as { provider?: string })?.provider ?? '')} onOk={v => setOk(o => ({ ...o, [r.id]: v }))} /> : null}
                    <button className="btn sm prism" disabled={busy === r.id || (r.target === 'payout.send' && !ok[r.id])} onClick={() => act(r, 'approve')}>{r.target === 'payout.send' ? 'Approve and send' : 'Approve'}</button>
                    <button className="btn sm ghost" disabled={busy === r.id || (notes[r.id] ?? '').trim().length < 3} onClick={() => act(r, 'reject')}>Reject</button>
                  </div>)}</td>
              </tr>))}</tbody></table>)}
      </Card>
      <ApprovalRules />
    </div>
  );
}
