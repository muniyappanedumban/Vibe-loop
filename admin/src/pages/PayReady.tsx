/* "Ready for payments" on the Finance home (backend pay_live.py): every step before real money, for the five gateways. Keys are never shown. The last switch opens only when one gateway has every step; only the owner opens it, any finance person closes it. */
import { useState } from 'react';
import { KIT } from '../App';
import { sure } from '../Ask';
import { api, useApi } from '../api';
import { rupees, todayIST } from '../financeHome';

type Gw = { name: string; set: boolean; webhookSet: boolean; mode: string | null; on: boolean; approved: boolean; lastTest: { ok: boolean; at: number; oldKeys: boolean } | null; missing: string[] };
type Ready = { live: boolean; ready: boolean; serverLock: boolean; missing: string[]; gateways: Gw[]; accountant: { name: string; date: string; ok: boolean } | null; trial: { gateway: string; reference: string; amount: number; ok: boolean; note: string } | null };
const NAME: Record<string, string> = { razorpay: 'Razorpay', cashfree: 'Cashfree', phonepe: 'PhonePe', paytm: 'Paytm', payu: 'PayU' };
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });

export function PayReady() {
  const { Card, Pill, Toggle } = KIT; const r = useApi<Ready>('/admin/money/live'); const me = useApi<{ role: string }>('/admin/me/permissions'); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const [who, setWho] = useState(''); const [day, setDay] = useState(todayIST()); const [pay, setPay] = useState({ gateway: 'razorpay', reference: '', amount: '1', note: '' });
  const d = r.data; if (!d) return <Card title="Ready for payments">{r.error ? <p className="note">{r.error}</p> : <p className="loading">Loading…</p>}</Card>;
  const go = async (f: () => Promise<unknown>) => { setBusy(true); setMsg(''); try { await f(); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const step = (body: Record<string, unknown>) => go(() => api('/admin/money/live/steps', { method: 'PUT', body }));
  const yes = (v: boolean, a = 'Yes', b = 'No') => <Pill tone={v ? 'mint' : 'amber'}>{v ? a : b}</Pill>;
  const flip = async () => { if (!d.live && !(await sure('Let customers pay with real money now?'))) return; await go(() => api('/admin/money/live', { method: 'PUT', body: { on: !d.live } })); };
  return <Card title="Ready for payments" extra={d.serverLock ? <Pill tone="coral">Locked on the server</Pill> : undefined}>
    <p className="muted small">{d.serverLock ? 'Payments are locked on the server itself. Nothing on this card can open them until that lock is taken off there. ' : ''}Every change here goes to the action log.</p>
    <table className="tbl"><thead><tr><th>Gateway</th><th>On</th><th>Account approved</th><th>Keys</th><th>Webhook</th><th>Mode</th><th>Last test</th></tr></thead><tbody>
      {d.gateways.map(g => <tr key={g.name}><td><b>{NAME[g.name]}</b><div className="muted small">{g.missing.length ? `Left: ${g.missing.join(', ')}` : 'Every step done'}</div></td>
        <td><Toggle on={g.on} label={`${NAME[g.name]} on`} disabled={busy} onClick={() => void go(() => api(`/admin/connect/plugs/${g.name}`, { method: 'PUT', body: { enabled: !g.on, reason: 'Ready for payments card' } }))} /></td>
        <td><Toggle on={g.approved} label={`${NAME[g.name]} account approved`} disabled={busy} onClick={() => void step({ approved: { gateway: g.name, yes: !g.approved } })} /></td>
        <td>{yes(g.set, 'Set', 'Not set')}</td><td>{yes(g.webhookSet, 'Set', 'Not set')}</td><td>{g.mode ?? '—'}</td>
        <td>{g.lastTest ? <>{yes(g.lastTest.ok && !g.lastTest.oldKeys, 'Passed', g.lastTest.oldKeys ? 'Old keys' : 'Failed')} <span className="muted small">{when(g.lastTest.at)}</span></> : <span className="muted">none</span>}{' '}
          <button className="btn sm" disabled={busy || !g.set} onClick={() => void go(async () => { const x = await api<{ ok: boolean; message: string }>(`/admin/integrations/${g.name}/test`, { method: 'POST' }); setMsg(`${NAME[g.name]}: ${x.message}`); })}>Test</button></td></tr>)}
    </tbody></table>
    <p className="small"><a href="#/plugs">Keys</a> · <a href="#/connect">Which gateway is first and second</a></p>
    <h4>Accountant check {d.accountant ? yes(d.accountant.ok) : yes(false)}</h4>
    {d.accountant ? <p className="small">{d.accountant.name}, {d.accountant.date}</p> : null}
    <div className="row"><input aria-label="accountant name" placeholder="Accountant's name" value={who} onChange={e => setWho(e.target.value)} /><input aria-label="date of the check" type="date" max={todayIST()} value={day} onChange={e => setDay(e.target.value)} />
      {[true, false].map(ok => <button key={String(ok)} className="btn sm" disabled={busy || who.trim().length < 2 || !day} onClick={() => void step({ accountant: { name: who.trim(), date: day, ok } })}>{ok ? 'Agreed' : 'Not agreed'}</button>)}</div>
    <h4>One small real payment {d.trial ? yes(d.trial.ok, 'Worked', 'Failed') : yes(false)}</h4>
    <p className="muted small">Make it in the gateway’s own dashboard (a payment link for a few rupees), check that the money arrived, then write it down here.</p>
    {d.trial ? <p className="small">{NAME[d.trial.gateway]}, {rupees(d.trial.amount)}, {d.trial.reference}{d.trial.note ? ` · ${d.trial.note}` : ''}</p> : null}
    <div className="row"><select aria-label="gateway of the payment" value={pay.gateway} onChange={e => setPay({ ...pay, gateway: e.target.value })}>{Object.entries(NAME).map(([k, n]) => <option key={k} value={k}>{n}</option>)}</select>
      <input aria-label="payment reference" placeholder="Payment reference" value={pay.reference} onChange={e => setPay({ ...pay, reference: e.target.value })} /><input className="narrow" type="number" min={1} max={1000} aria-label="amount in rupees" value={pay.amount} onChange={e => setPay({ ...pay, amount: e.target.value })} />
      <input aria-label="note" placeholder="Note" value={pay.note} onChange={e => setPay({ ...pay, note: e.target.value })} />
      {[true, false].map(ok => <button key={String(ok)} className="btn sm" disabled={busy || pay.reference.trim().length < 4} onClick={() => void step({ trial: { ...pay, reference: pay.reference.trim(), amount: Math.round(Number(pay.amount) * 100), ok } })}>{ok ? 'It worked' : 'It failed'}</button>)}</div>
    <h4>Real payments from customers {yes(d.live, 'Open', 'Shut')}</h4>
    <p className="muted small">{d.live ? 'Any finance person can shut this at once.' : d.ready ? 'Every step is done. Only the owner can open it.' : `Still to do: ${[...d.missing, ...(d.gateways.some(g => !g.missing.length) ? [] : ['every step of one gateway'])].join(', ')}.`}</p>
    <button className={`btn${d.live ? ' danger' : ''}`} disabled={busy || (!d.live && (!d.ready || me.data?.role !== 'owner'))} onClick={() => void flip()}>{d.live ? 'Shut real payments' : 'Open real payments'}</button>
    {msg ? <p className="note" role="alert">{msg}</p> : null}</Card>;
}
