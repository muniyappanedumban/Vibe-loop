/* Ads page: give spent ad money back to the advertiser's wallet, for example after invalid clicks. POST /admin/campaigns/{id}/refund (finance). */
import { useState } from 'react';
import { api } from '../api';

export function AdRefund({ id, name, spent, done }: { id: string; name: string; spent: number; done: (msg: string) => void }) {
  const [key, setKey] = useState<string | null>(null);      // one per opened form: a second tap never refunds twice
  const [rupees, setRupees] = useState(''); const [reason, setReason] = useState(''); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  if (!key) return <button className="btn sm ghost" onClick={() => setKey(crypto.randomUUID())}>Refund</button>;
  const paise = Math.round(Number(rupees) * 100);
  const send = async () => { setBusy(true); setMsg(null); try {
    const r = await api<{ duplicate?: boolean }>(`/admin/campaigns/${id}/refund`, { method: 'POST', body: { amount: paise, reason: reason.trim(), idempotencyKey: key } });
    setKey(null); setRupees(''); setReason(''); done(r.duplicate ? 'This refund was made already' : `₹${paise / 100} went back to the advertiser’s wallet`);
  } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <form aria-label={`Refund ${name}`} onSubmit={e => { e.preventDefault(); send(); }} style={{ display: 'grid', gap: 6 }}>
    <label className="small">Rupees to give back (spent: ₹{spent / 100}) <input type="number" min={0.01} max={spent / 100} step={0.01} value={rupees} onChange={e => setRupees(e.target.value)} required /></label>
    <label className="small">Reason. The advertiser will see this text. <input value={reason} minLength={3} maxLength={200} onChange={e => setReason(e.target.value)} required /></label>
    {msg ? <p className="small" role="alert">{msg}</p> : null}
    <div className="row"><button className="btn sm prism" disabled={busy || !(paise > 0) || reason.trim().length < 3}>Refund</button><button type="button" className="btn sm ghost" disabled={busy} onClick={() => setKey(null)}>Close</button></div>
  </form>;
}
