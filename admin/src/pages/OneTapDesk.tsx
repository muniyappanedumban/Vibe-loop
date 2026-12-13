/* R114 port (OneTapDesk from 7e6615a25): OneTap orders and rides placed through partner apps (vibeloop8 server, OFF: features.oneTapOrders
   + oneTapFood / oneTapRide, adults only). Counts only; people masked; opening an order's details needs a reason (kept, kept in the history) and never
   your own order. LoopVib takes no money here. GET /admin/onetap, GET /admin/onetap/orders (support.read), POST …/details (support). */
import { ask } from '../Ask';
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';

type AppRow = { app: string; name: string; connected: boolean; counts: Record<string, number> | null; people: number | null; states?: string[] };
type Order = { id: string; app: string; state: string; total: number | null; currency: string | null; ref: string | null; at: number; person: string; text?: string | null };
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

export function OneTapDesk() {
  const { Card, Pill } = KIT;
  const [apps, setApps] = useState<AppRow[] | null>(null); const [orders, setOrders] = useState<Order[]>([]);
  const [app, setApp] = useState(''); const [msg, setMsg] = useState<string | null>(null); const [open, setOpen] = useState<Order | null>(null);
  const load = useCallback(async () => {
    try { setApps((await api<{ apps: AppRow[] }>('/admin/onetap')).apps); setOrders(await api<Order[]>(`/admin/onetap/orders${app ? `?app=${app}` : ''}`)); }
    catch (e) { setMsg((e as Error).message); }
  }, [app]);
  useEffect(() => { load(); }, [load]);
  const details = async (o: Order) => {
    const reason = await ask('Why do you need to read this order? (5–300, kept in the audit log)') ?? '';
    if (reason.trim().length < 5) return;
    try { setOpen(await api<Order>(`/admin/onetap/orders/${encodeURIComponent(o.id)}/details`, { method: 'POST', body: { reason: reason.trim() } })); setMsg(null); }
    catch (e) { setMsg((e as Error).message); }
  };
  const areas = async (a: AppRow) => {
    const s = await ask(`${a.name}: states where it is open, as short codes with commas (TN, KL). Leave empty for all of India.`, (a.states ?? []).join(', ')); if (s === null) return;
    const reason = await ask('Why? (5–300, kept in the audit log)') ?? ''; if (reason.trim().length < 5) return;
    try { await api(`/admin/onetap/${a.app}/areas`, { method: 'PUT', body: { states: s.split(',').map(x => x.trim()).filter(Boolean), reason: reason.trim() } }); setMsg('Saved.'); load(); }
    catch (e) { setMsg((e as Error).message); }
  };
  if (!apps) return <Card title="OneTap"><p className="muted">{msg ?? 'Loading…'}</p></Card>;
  return <div className="grid">
    <Card title="OneTap partners" extra={<Pill tone="gray">OFF until switched on</Pill>}>
      <p className="muted small">Orders and rides placed in partner apps from inside LoopVib. LoopVib takes no money here. Switches: features.oneTapOrders, oneTapFood, oneTapRide (adults only).</p>
      <table className="tbl"><thead><tr><th>App</th><th>Partner</th><th>Orders by state</th><th>People</th><th>Open in</th></tr></thead><tbody>
        {apps.map(a => <tr key={a.app}><td>{a.name}</td><td><Pill tone={a.connected ? 'mint' : 'gray'}>{a.connected ? 'connected' : 'not connected'}</Pill></td>
          <td>{a.counts ? Object.entries(a.counts).map(([s, n]) => `${s}: ${n}`).join(' · ') : '—'}</td><td>{a.people ?? '—'}</td><td>{a.states?.length ? a.states.join(', ') : 'All of India'} <button className="btn sm ghost" onClick={() => areas(a)}>Change…</button></td></tr>)}
      </tbody></table>
    </Card>
    <Card title={`Orders · ${orders.length}`} extra={<select aria-label="App" value={app} onChange={e => setApp(e.target.value)}><option value="">All apps</option>{apps.map(a => <option key={a.app} value={a.app}>{a.name}</option>)}</select>}>
      {msg ? <p className="small" role="status">{msg}</p> : null}
      <table className="tbl"><thead><tr><th>When</th><th>App</th><th>Person</th><th>State</th><th>Total</th><th /></tr></thead><tbody>
        {orders.map(o => <tr key={o.id}><td>{when(o.at)}</td><td>{o.app}</td><td>{o.person}</td><td>{o.state}</td>
          <td>{o.total != null ? `${(o.total / 100).toLocaleString('en-IN')} ${o.currency ?? ''}` : '—'}</td>
          <td><button className="btn sm ghost" onClick={() => details(o)}>Details…</button></td></tr>)}
        {!orders.length ? <tr><td colSpan={6} className="muted small">No orders.</td></tr> : null}
      </tbody></table>
      {open ? <div className="card mt"><b>{open.id}</b><p className="small">Partner ref: {open.ref ?? '—'}</p><p style={{ whiteSpace: 'pre-wrap' }}>{open.text ?? '(no contact text)'}</p>
        <button className="btn sm ghost" onClick={() => setOpen(null)}>Close</button></div> : null}
    </Card>
  </div>;
}
