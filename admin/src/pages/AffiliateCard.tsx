// L1495 creator affiliate links (features.creatorAffiliate, OFF). A statement only: nothing here pays anybody.
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';

type Cfg = { percent: number; windowDays: number; linksPerDay: number; on: boolean; payouts: boolean };
type Link = { code: string; by: string; product: string; seller: string; paused: boolean; opens: number; paidOrders: number; paidAmount: number; commission: number };
const inr = (p: number) => `₹${(p / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;

export default function AffiliateCard() {
  const { Card, Pill } = KIT;
  const [cfg, setCfg] = useState<Cfg | null>(null); const [links, setLinks] = useState<Link[]>([]); const [msg, setMsg] = useState<string | null>(null);
  const load = useCallback(async () => {
    try { setCfg(await api<Cfg>('/admin/affiliate/settings')); setLinks((await api<{ items: Link[] }>('/admin/affiliate/links')).items); } catch { setCfg(null); }
  }, []);
  useEffect(() => { load(); }, [load]);
  if (!cfg) return null;
  const save = async () => {
    try {
      const r = await api<{ approvalRequired?: boolean }>('/admin/affiliate/settings', { method: 'PUT', body: { percent: Number(cfg.percent), windowDays: Number(cfg.windowDays), linksPerDay: Number(cfg.linksPerDay) } });
      setMsg(r.approvalRequired ? 'Sent for approval: a different finance person must approve it.' : 'Saved successfully.'); await load();
    } catch (e) { setMsg((e as Error).message); }
  };
  const pause = async (l: Link) => {
    const reason = l.paused ? 'checked, link is fine' : 'held for a fraud check';
    try { await api(`/admin/affiliate/links/${l.code}/pause`, { method: 'POST', body: { paused: !l.paused, reason } }); await load(); } catch (e) { setMsg((e as Error).message); }
  };
  const num = (k: 'percent' | 'windowDays' | 'linksPerDay', label: string) => <label>{label} <input type="number" value={cfg[k]} onChange={e => setCfg({ ...cfg, [k]: Number(e.target.value) })} style={{ width: 90 }} /></label>;
  return <Card title="Creator affiliate links">
    <p><Pill tone={cfg.on ? 'ok' : 'muted'}>{cfg.on ? 'Switch on' : 'Switch off'}</Pill> <Pill tone="muted">No payouts</Pill> Commission is shown on real paid orders only. Nothing is paid from here.</p>
    <div className="row">{num('percent', 'Commission %')}{num('windowDays', 'Days a link counts')}{num('linksPerDay', 'New links a person can make in a day')}<button type="button" className="btn sm" onClick={save}>Save (needs a second person)</button></div>
    {msg ? <p>{msg}</p> : null}
    {links.length ? <table><thead><tr><th>Link</th><th>Made by</th><th>Product</th><th className="num">Opens</th><th className="num">Paid orders</th><th className="num">Sales</th><th className="num">Commission</th><th /></tr></thead>
      <tbody>{links.map(l => <tr key={l.code}><td>{l.code}</td><td>{l.by}</td><td>{l.product}</td><td className="num">{l.opens}</td><td className="num">{l.paidOrders}</td><td className="num">{inr(l.paidAmount)}</td><td className="num">{inr(l.commission)}</td>
        <td><button type="button" className="btn sm" onClick={() => pause(l)}>{l.paused ? 'Resume' : 'Pause'}</button></td></tr>)}</tbody></table> : <p>No links yet.</p>}
  </Card>;
}
