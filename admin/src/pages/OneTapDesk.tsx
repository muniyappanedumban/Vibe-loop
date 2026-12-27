/* R114 port (OneTapDesk from 7e6615a25): OneTap orders and rides placed through partner apps (vibeloop8 server, OFF: features.oneTapOrders
   + oneTapFood / oneTapRide, adults only). Counts only; people masked; opening an order's details needs a reason (kept, kept in the history) and never
   your own order. LoopVib takes no money here. GET /admin/onetap, GET /admin/onetap/orders (support.read), POST …/details (support). */
import { noted } from '../noted';
import { ask } from '../Ask';
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { SwitchHere } from '../TurnOn';
import { api } from '../api';
import { codeWord } from '../plainWords';

type AppRow = { app: string; name: string; connected: boolean; counts: Record<string, number> | null; people: number | null; states?: string[] };
type Asks = { more: boolean; kinds: { kind: string; switch: string; on: boolean; own: boolean; counts: Record<string, number>; shops: number }[]; shops: { shop: string; name: string; status: string; town: string | null; kinds: string[]; hidden: string[] }[] };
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
    const reason = await noted(`${a.name}: states where it is open`);
    try { await api(`/admin/onetap/${a.app}/areas`, { method: 'PUT', body: { states: s.split(',').map(x => x.trim()).filter(Boolean), reason: reason.trim() } }); setMsg('Saved successfully.'); load(); }
    catch (e) { setMsg((e as Error).message); }
  };
  // One Tap requests to LoopVib businesses (backend onetap_requests.py): counts and shops only; who asked, and for what, stays between the two
  const [asks, setAsks] = useState<Asks | null>(null); const [asksMsg, setAsksMsg] = useState<string | null>(null);
  const loadAsks = useCallback(async () => { try { setAsks(await api<Asks>('/admin/onetap/requests')); } catch (e) { setAsksMsg((e as Error).message); } }, []);
  useEffect(() => { loadAsks(); }, [loadAsks]);
  const change = async (go: (reason: string) => Promise<unknown>, what = '') => {
    const reason = what ? await noted(what) : (await ask('Why? (5–300, kept in the audit log)') ?? '').trim(); if (!reason) return; if (reason.length < 5) { setAsksMsg('Write a reason of 5 letters or more.'); return; }
    try { await go(reason); setAsksMsg('Saved successfully.'); await loadAsks(); } catch (e) { setAsksMsg((e as Error).message); }
  };
  const flip = (k: Asks['kinds'][number]) => change(reason => api(`/admin/features/center/${k.switch}/switch`, { method: 'PUT', body: { on: !k.own, reason } }), `One Tap requests: ${k.switch} ${k.own ? 'off' : 'on'}`);
  const hide = (shop: string, kind: string, hidden: boolean) => change(reason => api(`/admin/onetap/shops/${encodeURIComponent(shop)}/hide`, { method: 'POST', body: { kind, hidden, reason } }));
  if (!apps) return <Card title="OneTap"><p className="muted">{msg ?? 'Loading…'}</p></Card>;
  return <div className="grid">
    <Card title="One Tap requests to shops" extra={<Pill tone="gray">Adults only</Pill>}>
      <p className="muted small">A person asks a verified LoopVib business; the business answers in its own words. Nothing is booked or paid here. What people wrote isn't shown to staff.</p> <SwitchHere k={['oneTap', 'businessBuzz']} />
      {asksMsg ? <p className="small" role="status">{asksMsg}</p> : null}
      {!asks ? <p className="muted small">{asksMsg ? '' : 'Loading…'}</p> : <>
        <table className="tbl"><thead><tr><th>Kind</th><th>Now</th><th>Requests by state</th><th>Shops</th><th /></tr></thead><tbody>
          {asks.kinds.map(k => <tr key={k.kind}><td>{codeWord(k.kind)}</td><td><Pill tone={k.on ? 'mint' : 'gray'}>{k.on ? 'on' : k.own ? 'waits for a main switch' : 'off'}</Pill></td>
            <td>{Object.entries(k.counts).map(([s, n]) => `${s}: ${n}`).join(' · ') || '—'}</td><td>{k.shops}</td>
            <td><button className="btn sm ghost" onClick={() => flip(k)}>{k.own ? 'Switch off…' : 'Switch on…'}</button></td></tr>)}
        </tbody></table>
        <table className="tbl mt"><thead><tr><th>Shop</th><th>Town</th><th>Takes (press to hide or show)</th></tr></thead><tbody>
          {asks.shops.map(s => <tr key={s.shop}><td>{s.name}{s.status !== 'verified' ? <span className="muted small"> · {codeWord(s.status)}, not shown to people</span> : null}</td><td>{s.town ?? '—'}</td>
            <td>{[...new Set([...s.kinds, ...s.hidden])].map(k => <button key={k} className="btn sm ghost" onClick={() => hide(s.shop, k, !s.hidden.includes(k))}>{k}: {s.hidden.includes(k) ? 'hidden' : 'shown'}</button>)}{!s.kinds.length && !s.hidden.length ? '—' : null}</td></tr>)}
          {!asks.shops.length ? <tr><td colSpan={3} className="muted small">No shop has chosen a kind yet.</td></tr> : null}
        </tbody></table>
        {asks.more ? <p className="muted small">Only the first 500 shops are listed.</p> : null}</>}
    </Card>
    <Card title="OneTap partners" extra={<Pill tone="gray">OFF until switched on</Pill>}>
      <p className="muted small">Orders and rides placed in partner apps from inside LoopVib. LoopVib takes no money here. Adults only.</p> <SwitchHere k={['oneTapOrders', 'oneTapFood', 'oneTapRide']} />
      <table className="tbl"><thead><tr><th>App</th><th>Partner</th><th>Orders by state</th><th>People</th><th>Open in</th></tr></thead><tbody>
        {apps.map(a => <tr key={a.app}><td>{a.name}</td><td><Pill tone={a.connected ? 'mint' : 'gray'}>{a.connected ? 'connected' : 'not connected'}</Pill></td>
          <td>{a.counts ? Object.entries(a.counts).map(([s, n]) => `${s}: ${n}`).join(' · ') : '—'}</td><td>{a.people ?? '—'}</td><td>{a.states?.length ? a.states.join(', ') : 'All of India'} <button className="btn sm ghost" onClick={() => areas(a)}>Change…</button></td></tr>)}
      </tbody></table>
    </Card>
    <Card title={`Orders · ${orders.length}`} extra={<select aria-label="App" value={app} onChange={e => setApp(e.target.value)}><option value="">All apps</option>{apps.map(a => <option key={a.app} value={a.app}>{a.name}</option>)}</select>}>
      {msg ? <p className="small" role="status">{msg}</p> : null}
      <table className="tbl"><thead><tr><th>When</th><th>App</th><th>Person</th><th>State</th><th>Total</th><th /></tr></thead><tbody>
        {orders.map(o => <tr key={o.id}><td>{when(o.at)}</td><td>{o.app}</td><td>{o.person}</td><td>{codeWord(o.state)}</td>
          <td>{o.total != null ? `${(o.total / 100).toLocaleString('en-IN')} ${o.currency ?? ''}` : '—'}</td>
          <td><button className="btn sm ghost" onClick={() => details(o)}>Details…</button></td></tr>)}
        {!orders.length ? <tr><td colSpan={6} className="muted small">No orders.</td></tr> : null}
      </tbody></table>
      {open ? <div className="card mt"><b>{open.id}</b><p className="small">Partner ref: {open.ref ?? '—'}</p><p style={{ whiteSpace: 'pre-wrap' }}>{open.text ?? '(no contact text)'}</p>
        <button className="btn sm ghost" onClick={() => setOpen(null)}>Close</button></div> : null}
    </Card>
  </div>;
}
