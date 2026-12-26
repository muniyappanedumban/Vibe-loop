/* R138 B break-glass: emergency info is opened only by two people (one asks, a Super admin who is not them approves), for a listed reason,
   read-only for 15 minutes after approval, by the person who asked. Every view is logged in the append-only emergency log and the person is
   told at once (who-role, when, reason). The data shows with a watermark of who is looking, is never cached, and disappears when the window ends. */
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';
import { REASONS, REASON_TEXT, canApprove, canView, maySeeInfo, minutesLeft, normId, requestProblem, type Req } from '../breakGlass';
import { type Fail, failOf, Off } from '../TurnOn';
import { WorkLine, useUrgentFirst } from './WorkMeta';

type View = { contacts: { name: string; relation: string; phone: string }[]; bloodGroup?: string | null; medicalNotes?: string | null; city?: string | null; watermark: string; expiresAt: number };
const when = (t?: number | null) => (t ? new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '-');

export function EmergencyDesk() {
  const { Card, Pill } = KIT; const first = useUrgentFirst('emergency');
  const [items, setItems] = useState<Req[] | null>(null); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [f, setF] = useState({ userShortId: '', reason: 'risk_to_life', proofRef: '', note: '' }); const [why, setWhy] = useState<Record<string, string>>({});
  const [open, setOpen] = useState<{ id: string; v: View } | null>(null); const [now, setNow] = useState(Date.now());
  const [role, setRole] = useState<string | undefined>();
  useEffect(() => { api<{ role: string }>('/admin/me/permissions').then(r => setRole(r.role), () => {}); }, []);
  const [fail, setFail] = useState<Fail | null>(null);
  const load = useCallback(async () => { try { setItems((await api<{ items: Req[] }>('/admin/emergency/requests')).items); setFail(null); } catch (e) { setItems([]); setFail(failOf(e)); } }, []);
  useEffect(() => { load(); }, [load]);
  useEffect(() => { const t = setInterval(() => setNow(Date.now()), 15_000); return () => clearInterval(t); }, []);
  useEffect(() => { if (open && now >= open.v.expiresAt) setOpen(null); }, [now, open]);   // the window ends: the data leaves the screen
  const run = async (fn: () => Promise<unknown>, ok: string) => { setBusy(true); setMsg(null); try { await fn(); setMsg(ok); await load(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const ask = () => { const p = requestProblem(f); if (p) { setMsg(p); return; }
    run(() => api('/admin/emergency/requests', { method: 'POST', body: { ...f, userShortId: normId(f.userShortId), proofRef: f.proofRef.trim(), note: f.note.trim() } }), 'Asked. A Super admin who is not you must approve it.'); };
  const decide = (r: Req, d: 'approve' | 'refuse') => { const reason = (why[r.id] ?? '').trim(); if (reason.length < 5) { setMsg('Write why (5 characters or more)'); return; }
    run(() => api(`/admin/emergency/requests/${encodeURIComponent(r.id)}/${d}`, { method: 'POST', body: { reason } }), d === 'approve' ? 'Approved: the person who asked has 15 minutes' : 'Refused'); };
  const view = (r: Req) => run(async () => setOpen({ id: r.id, v: await api<View>(`/admin/emergency/requests/${encodeURIComponent(r.id)}/view`) }), 'Opened. This is logged and the person is being told.');
  return <div className="grid">
    {msg ? <p className="small" role="status">{msg}</p> : null}
    {fail ? <Off r={{ ...fail, reload: () => void load() }} /> : null}
    {maySeeInfo(role) ? <Card title="Ask to open emergency info">
      <p className="muted small">Only for a risk to life, a missing person, child safety or a medical emergency. Police and court requests go through Legal orders, not here. A second person approves; the person is told when it is opened.</p>
      <div className="row">
        <input aria-label="LoopVib ID" placeholder="LoopVib ID (5 characters)" maxLength={9} value={f.userShortId} onChange={e => setF({ ...f, userShortId: e.target.value })} />
        <select aria-label="Reason" value={f.reason} onChange={e => setF({ ...f, reason: e.target.value })}>{REASONS.map(r => <option key={r} value={r}>{REASON_TEXT[r]}</option>)}</select>
        <input aria-label="Proof reference" placeholder="Proof (ticket, call or case no.)" maxLength={80} value={f.proofRef} onChange={e => setF({ ...f, proofRef: e.target.value })} />
        <input aria-label="Note" placeholder="Note (optional, 300)" maxLength={300} value={f.note} onChange={e => setF({ ...f, note: e.target.value })} />
        <button className="btn sm" disabled={busy} onClick={ask}>Ask</button></div>
    </Card> : <p className="small muted">Only a super admin or the owner can ask to open emergency info.</p>}
    <Card title={`Requests · ${items?.length ?? '…'}`}>
      <table className="tbl"><thead><tr><th>ID</th><th>Reason</th><th>Proof</th><th>Status</th><th>When</th><th>Action</th></tr></thead><tbody>
        {first(items ?? [], r => r.status === 'pending' && r.id).map(r => <tr key={r.id}><td><code>{r.userShortId}</code></td><td>{REASON_TEXT[r.reason] ?? r.reason}{r.status === 'pending' ? <WorkLine q="emergency" id={r.id} at={r.requestedAt} label={`the request for ${r.userShortId}`} /> : null}</td><td>{r.proofRef}</td>
          <td><Pill tone={r.status === 'approved' ? 'mint' : r.status === 'refused' ? 'coral' : 'amber'}>{r.status}</Pill>{r.mine ? <span className="small muted"> yours</span> : null}</td>
          <td>{when(r.requestedAt)}</td>
          <td>{canApprove(r) ? <span className="row"><input aria-label={`Reason for ${r.id}`} placeholder="Why (5+)" maxLength={300} value={why[r.id] ?? ''} onChange={e => setWhy({ ...why, [r.id]: e.target.value })} />
              <button className="btn sm" disabled={busy} onClick={() => decide(r, 'approve')}>Approve</button><button className="btn sm ghost" disabled={busy} onClick={() => decide(r, 'refuse')}>Refuse</button></span>
            : canView(r, now) ? <button className="btn sm danger" disabled={busy} onClick={() => view(r)}>Open ({minutesLeft(r, now)} min left)</button>
            : <span className="muted small">{r.status === 'pending' ? 'waiting for another person' : '-'}</span>}</td></tr>)}
        {items && !items.length ? <tr><td colSpan={6} className="muted small">No requests.</td></tr> : null}
      </tbody></table>
    </Card>
    {open ? <Card title="Emergency info (read-only)" extra={<Pill tone="coral">{`closes in ${Math.max(0, Math.ceil((open.v.expiresAt - now) / 60_000))} min`}</Pill>}>
      <div style={{ position: 'relative' }}>
        <div aria-hidden style={{ position: 'absolute', inset: 0, opacity: 0.12, fontSize: 22, transform: 'rotate(-18deg)', pointerEvents: 'none', overflow: 'hidden', whiteSpace: 'pre-wrap' }}>{`${open.v.watermark}\n`.repeat(8)}</div>
        <ul>{open.v.contacts.map((c, i) => <li key={i}>{c.name} ({c.relation}): {c.phone}</li>)}</ul>
        <p>Blood group: {open.v.bloodGroup || '-'} · City: {open.v.city || '-'}</p>
        {open.v.medicalNotes ? <p>Medical notes: {open.v.medicalNotes}</p> : null}
        <p className="small muted">Shown to: {open.v.watermark}. Do not copy or share beyond what the emergency needs.</p>
      </div>
      <button className="btn sm ghost" onClick={() => setOpen(null)}>Close</button>
    </Card> : null}
  </div>;
}
