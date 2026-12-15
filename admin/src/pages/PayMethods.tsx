/* ADMIN-4 Payment methods (INR): UPI (intent / collect / QR, per-transaction cap), cards, netbanking, wallets, minimum.
   GET/PUT /admin/money/methods (finance perm; audited). New orders only; the app reads payments.methods from /app-config. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { StoreRules } from './CareCards';
import { api, useApi } from '../api';

type Methods = { upi: { enabled: boolean; intent: boolean; collect: boolean; qr: boolean; maxPerTxn: number }; card: boolean; netbanking: boolean; wallet: boolean; minOrder: number; maxOf: Record<'card' | 'netbanking' | 'wallet', number>; unreadable?: boolean };

export function PayMethods() {
  const { Card, ApiErr } = KIT;
  const cur = useApi<Methods>('/admin/money/methods');
  const [m, setM] = useState<Methods | null>(null); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  useEffect(() => { if (cur.data) setM(cur.data); }, [cur.data]);
  if (!m) return cur.error ? <ApiErr msg={cur.error} retry={cur.reload} /> : <Card title="Payment methods"><p className="muted">Loading…</p></Card>;
  const tog = (label: string, on: boolean, set: (v: boolean) => void, disabled = false) => (
    <label className="row small" key={label}><input type="checkbox" checked={on} disabled={disabled} onChange={e => set(e.target.checked)} /> {label}</label>);
  const save = async () => { if (busy) return; setBusy(true); try { const r = await api<Methods & { approvalRequired?: boolean; message?: string }>('/admin/money/methods', { method: 'PUT', body: m }); if (r.approvalRequired) { setMsg(r.message ?? 'Sent for approval. Nothing has changed yet'); cur.reload(); } else { setM(r); setMsg('Saved — applies to new orders'); } } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return (
    <div className="grid">
      <Card title="UPI">
        {msg ? <p className="small">{msg}</p> : null}
        {m.unreadable ? <p className="small" role="alert">The saved settings can't be read, so no payment is taken. Choose them anew and save. Nothing below is saved yet.</p> : null}
        {tog('UPI on', m.upi.enabled, v => setM({ ...m, upi: { ...m.upi, enabled: v } }))}
        {tog('UPI intent (open a UPI app)', m.upi.intent, v => setM({ ...m, upi: { ...m.upi, intent: v } }), !m.upi.enabled)}
        {tog('UPI collect (enter UPI ID)', m.upi.collect, v => setM({ ...m, upi: { ...m.upi, collect: v } }), !m.upi.enabled)}
        {tog('UPI QR', m.upi.qr, v => setM({ ...m, upi: { ...m.upi, qr: v } }), !m.upi.enabled)}
        <label className="row small">Max per transaction (₹) <input type="number" min={1} max={500000} value={m.upi.maxPerTxn / 100} onChange={e => setM({ ...m, upi: { ...m.upi, maxPerTxn: Math.round(Number(e.target.value) * 100) } })} /></label>
      </Card>
      <Card title="Other methods">
        {tog('Cards', m.card, v => setM({ ...m, card: v }))}
        {tog('Netbanking', m.netbanking, v => setM({ ...m, netbanking: v }))}
        {tog('Wallets', m.wallet, v => setM({ ...m, wallet: v }))}
        <label className="row small">Minimum payment (₹) <input type="number" min={1} max={10000} value={m.minOrder / 100} onChange={e => setM({ ...m, minOrder: Math.round(Number(e.target.value) * 100) })} /></label>
        {([['card', 'cards'], ['netbanking', 'netbanking'], ['wallet', 'wallets']] as const).map(([k, l]) => <label className="row small" key={k}>Largest payment with {l} (₹, 0 = no limit) <input type="number" min={0} max={1000000} value={m.maxOf[k] / 100} onChange={e => setM({ ...m, maxOf: { ...m.maxOf, [k]: Math.round(Number(e.target.value) * 100) } })} /></label>)}
        <div className="row mt"><button className="btn sm prism" disabled={busy} aria-busy={busy} onClick={save}>{busy ? 'Saving…' : 'Save'}</button></div>
        <p className="muted small">A payment provider's own page picks the UPI way by itself. These three UPI choices are for the payment screen inside the app and for test payments.</p>
      </Card>
      <StoreRules />
    </div>
  );
}
