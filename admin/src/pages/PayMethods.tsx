/* ADMIN-4 Payment methods (INR): UPI (intent / collect / QR, per-transaction cap), cards, netbanking, wallets, minimum.
   GET/PUT /admin/money/methods (finance perm; audited). New orders only; the app reads payments.methods from /app-config. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

type Methods = { upi: { enabled: boolean; intent: boolean; collect: boolean; qr: boolean; maxPerTxn: number }; card: boolean; netbanking: boolean; wallet: boolean; minOrder: number };

export function PayMethods() {
  const { Card } = KIT;
  const cur = useApi<Methods>('/admin/money/methods');
  const [m, setM] = useState<Methods | null>(null); const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => { if (cur.data) setM(cur.data); }, [cur.data]);
  if (!m) return <Card title="Payment methods"><p className="muted">{cur.error ?? 'Loading…'}</p></Card>;
  const tog = (label: string, on: boolean, set: (v: boolean) => void, disabled = false) => (
    <label className="row small" key={label}><input type="checkbox" checked={on} disabled={disabled} onChange={e => set(e.target.checked)} /> {label}</label>);
  const save = async () => { try { setM(await api<Methods>('/admin/money/methods', { method: 'PUT', body: m })); setMsg('Saved — applies to new orders'); } catch (e) { setMsg((e as Error).message); } };
  return (
    <div className="grid">
      <Card title="UPI">
        {msg ? <p className="small">{msg}</p> : null}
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
        <div className="row mt"><button className="btn sm prism" onClick={save}>Save</button></div>
        <p className="muted small">Hosted payment pages choose the UPI flow themselves; the intent/collect/QR switches steer the app and the sandbox checkout.</p>
      </Card>
    </div>
  );
}
