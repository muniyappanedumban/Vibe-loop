/* Reward points (features.credits): staff give or correct somebody's points. Not money and not wallet credits. POST /admin/credits/grant (ops permission, audited). */
import { PersonBox } from './PersonBox';
import { useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';

const EMPTY = { userId: '', amount: '', reason: '' };
export function PointsCard() {
  const { Card } = KIT; const [f, setF] = useState(EMPTY); const [id, setId] = useState(() => crypto.randomUUID()); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const edit = (x: Partial<typeof EMPTY>) => { setF({ ...f, ...x }); setId(crypto.randomUUID()); };      // one id per exact change: a second click never gives twice
  const n = Number(f.amount); const ok = f.userId.trim() !== '' && Number.isInteger(n) && n !== 0 && Math.abs(n) <= 10000 && f.reason.trim().length >= 3;
  const save = async () => { setBusy(true); setMsg('');
    try { const r = await api<{ balance: number }>('/admin/credits/grant', { method: 'POST', body: { userId: f.userId.trim(), amount: n, reason: f.reason.trim(), requestId: id } }); edit({ amount: '', reason: '' }); setMsg(`Saved. They now have ${r.balance} points.`); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Card title="Reward points">
    <p className="muted small">Points are not money and can’t be paid out. Use a minus to correct a mistake.</p>
    <div className="row"><PersonBox aria-label="Person id for points" disabled={busy} placeholder="Name, @name or ID" maxLength={40} value={f.userId} onChange={e => edit({ userId: e.target.value })} />
      <input aria-label="Points" disabled={busy} type="number" step={1} min={-10000} max={10000} placeholder="Points, e.g. 50 or -50" value={f.amount} onChange={e => edit({ amount: e.target.value })} />
      <input aria-label="Reason for the points" disabled={busy} placeholder="Why" maxLength={40} value={f.reason} onChange={e => edit({ reason: e.target.value })} />
      <button className="btn sm" disabled={busy || !ok} onClick={save}>Save</button></div>
    {msg ? <p className="small" role="status">{msg}</p> : null}
  </Card>;
}
