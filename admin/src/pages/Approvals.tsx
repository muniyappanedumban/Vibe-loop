/* Approvals inbox (#80): maker-checker for money actions. A second finance staff member approves or rejects what someone
   else requested (refunds, payouts, adjustments, commission rules, credit lines, tax settings). You can't approve your
   own request — you can only cancel it. GET/POST /admin/approvals/requests… */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

type Req = { id: string; action: string; target: string; payload: unknown; amount: number | null; summary: string; status: string;
  requestedBy: string; decidedBy: string | null; note: string; result: unknown; at: number; decidedAt: number | null; mine: boolean; look?: string; stuck?: boolean };
const when = (t?: number | null) => (t ? new Date(t).toLocaleString(undefined, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '—');
const inr = (n: number | null) => (n == null ? '—' : `₹${(n / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`);
const ACTION: Record<string, string> = { refund: 'Refund', payout: 'Payout', payout_paid: 'Send payout', adjustment: 'Ledger adjustment', commission: 'Commission rule', credit_line: 'Credit line', tax: 'Tax settings', policy: 'Safety policy change', settings: 'Approval settings' };

export function Approvals() {
  const { Card, Pill } = KIT;
  const [status, setStatus] = useState<'pending' | 'executing' | 'executed' | 'failed' | 'rejected' | 'expired'>('pending');
  const list = useApi<Req[]>(`/admin/approvals/requests?status=${status}`);
  const [notes, setNotes] = useState<Record<string, string>>({}); const [busy, setBusy] = useState<string | null>(null); const [msg, setMsg] = useState<string | null>(null);
  const act = async (r: Req, what: 'approve' | 'reject' | 'cancel') => {
    setBusy(r.id); setMsg(null);
    try { await api(`/admin/approvals/requests/${r.id}/${what}`, { method: 'POST', body: what === 'cancel' ? undefined : { note: notes[r.id] ?? '' } }); setMsg(`${ACTION[r.action] ?? r.action}: ${what === 'approve' ? 'approved and carried out' : what === 'reject' ? 'rejected' : 'cancelled'}`); list.reload(); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(null); }
  };
  return (
    <div className="grid">
      <Card title="Approvals" extra={<div className="row">{(['pending', 'executing', 'executed', 'failed', 'rejected', 'expired'] as const).map(s => <button key={s} className={'btn sm ' + (status === s ? 'prism' : 'ghost')} onClick={() => setStatus(s)}>{s}</button>)}</div>}>
        <p className="muted small">Money actions above the thresholds need a second person. Approving carries the action out immediately; your own requests can only be cancelled.</p>
        {msg ? <p className="small">{msg}</p> : null}
        {list.error ? <p className="muted">{list.error}</p> : list.loading && !list.data ? <p className="muted">Loading…</p> : !list.data?.length ? <p className="muted">Nothing {status}.</p> : (
          <table className="mt"><thead><tr><th>Action</th><th>What</th><th>Amount</th><th>Requested</th><th>Status</th><th /></tr></thead>
            <tbody>{list.data.map(r => (
              <tr key={r.id}>
                <td><b>{ACTION[r.action] ?? r.action}</b><div className="small muted"><code>{r.target}</code></div></td>
                <td style={{ maxWidth: 320 }}>{r.summary}</td>
                <td>{inr(r.amount)}</td>
                <td className="small">{r.requestedBy}{r.mine ? ' (you)' : ''}<br />{when(r.at)}</td>
                <td><Pill tone={r.status === 'executed' ? 'green' : r.status === 'pending' || (r.status === 'executing' && !r.stuck) ? 'amber' : 'red'}>{r.status}</Pill>{r.decidedBy ? <div className="small muted">{r.decidedBy} · {when(r.decidedAt)}{r.note ? ` · ${r.note}` : ''}</div> : null}</td>
                <td>{r.status === 'executing' ? <div className="small">{r.stuck ? `Approved ${Math.floor((Date.now() - (r.decidedAt ?? r.at)) / 60_000)} min ago and never finished: the server stopped in between. It may or may not have been done. Check: ${r.look} Then ask again only if it wasn't done.` : 'Being carried out now.'}</div> : r.status !== 'pending' ? null : r.mine ? (
                  <button className="btn sm ghost" disabled={busy === r.id} onClick={() => act(r, 'cancel')}>Cancel my request</button>
                ) : (
                  <div className="row" style={{ gap: 6, alignItems: 'center' }}>
                    <input aria-label={`Note for ${r.id}`} placeholder="Note (needed to reject)" value={notes[r.id] ?? ''} onChange={e => setNotes(n => ({ ...n, [r.id]: e.target.value }))} style={{ minWidth: 170 }} />
                    <button className="btn sm prism" disabled={busy === r.id} onClick={() => act(r, 'approve')}>Approve</button>
                    <button className="btn sm ghost" disabled={busy === r.id || (notes[r.id] ?? '').trim().length < 3} onClick={() => act(r, 'reject')}>Reject</button>
                  </div>)}</td>
              </tr>))}</tbody></table>)}
      </Card>
    </div>
  );
}
