/* Dispatch desk (shop_dispatch.py; switch dispatchPlus in the feature centre, OFF): nearest free drivers, assign, reassign, batches of one store going the same way. */
import { useState } from 'react';
import { KIT } from '../App';
import { SwitchHere } from '../TurnOn';
import { api, useApi } from '../api';
import { ask } from '../Ask';
import { codeWord } from '../plainWords';

type Near = { id: string; name: string; vehicle: string; away: number | null; minutes: number | null; takesDesk: boolean };
type Row = { id: string; state: string; from: string; area: string; work: string; driver: string | null; near: Near[] };
type D = { rows: Row[]; batches: string[][]; atOnce: number; help: string | null };
const km = (m: number | null) => m == null ? '' : m < 1000 ? `${m} m` : `${(m / 1000).toFixed(1)} km`;

export function ShopDispatch() {
  const { Card, Gate } = KIT; const r = useApi<D>('/admin/shop/dispatch'); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const go = async (path: string, body: object, what: string) => {
    const reason = (await ask(`Reason to ${what}`))?.trim(); if (!reason || reason.length < 3) return;
    setBusy(true); setMsg(''); try { await api(path, { method: 'POST', body: { ...body, reason } }); setMsg('Done.'); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  return <div className="grid"><Gate rs={[r]}>{() => {
    const d = r.data!; const byId = Object.fromEntries(d.rows.map(x => [x.id, x]));
    return <>
      <Card title="Dispatch desk">
        <p className="small">{d.help ?? 'Give open deliveries to a free driver, move a job before pickup, or send one store\'s orders going the same way with one driver.'} A driver takes at most {d.atOnce} at once.</p> <SwitchHere k={'dispatchPlus'} />
        {msg ? <p className="small" role="status">{msg}</p> : null}
      </Card>
      {d.batches.length ? <Card title="Same way, same store">{d.batches.map(b => { const near = byId[b[0]]?.near.filter(n => n.takesDesk) ?? [];
        return <div key={b.join()} className="row mt"><span className="small">{b.length} orders from {byId[b[0]]?.from} to {byId[b[0]]?.area}</span>
          {near.slice(0, 3).map(n => <button key={n.id} className="btn sm" disabled={busy} onClick={() => go('/admin/shop/dispatch/batch', { jobIds: b, driverId: n.id }, `send ${b.length} orders with ${n.name}`)}>All with {n.name} ({km(n.away)})</button>)}</div>; })}</Card> : null}
      <Card title={`Deliveries (${d.rows.length})`}>
        {d.rows.length ? <div style={{ overflowX: 'auto' }}><table className="table"><thead><tr><th>From</th><th>Area</th><th>State</th><th>Nearest free drivers</th><th /></tr></thead><tbody>
          {d.rows.map(x => <tr key={x.id}><td>{x.from}</td><td>{x.area}</td><td>{codeWord(x.state)}</td>
            <td>{x.state === 'open' ? (x.near.length ? x.near.map(n => <button key={n.id} className="btn sm ghost" disabled={busy || !n.takesDesk} title={n.takesDesk ? '' : 'Takes only jobs they choose'} onClick={() => go(`/admin/shop/dispatch/${x.id}/assign`, { driverId: n.id }, `give it to ${n.name}`)}>{n.name} · {km(n.away)}{n.minutes != null ? ` · ~${n.minutes} min` : ''}</button>) : <span className="small">Nobody free nearby</span>) : <span className="small">With a driver</span>}</td>
            <td>{x.state === 'taken' ? <button className="btn sm" disabled={busy} onClick={() => go(`/admin/shop/dispatch/${x.id}/reassign`, {}, 'open it again for other drivers')}>Move</button> : null}</td></tr>)}
        </tbody></table></div> : <p className="small">No open or running deliveries.</p>}
      </Card></>;
  }}</Gate></div>;
}
