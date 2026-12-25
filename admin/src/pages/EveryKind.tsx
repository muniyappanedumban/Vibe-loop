/* Everything we collect (owner, 26 Dec): each kind of payment with its switch, its price page, what came in, what went back, our share and the GST. GET /admin/money/collected (sales_report.py).
   The switch is the same `pay_<kind>` as in "What people can pay for"; the GST rates are in GST & invoices, Tax rules. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, downloadCsv, useApi } from '../api';
import { Off } from '../TurnOn';

type Kind = { kind: string; name: string; switch: string; on: boolean; open: boolean; orders: number; collected: number; refunded: number; kept: number; gst: number; gstBps: number | null; waiting: number; priceBy: string; page: string };
type All = { main: boolean; gstOn: boolean; kinds: Kind[]; services: { section: string; prices: number; onSale: number; items: { code: string; name: string; price: number; on: boolean; sold: number }[] }[]; adsShown: number; checks: { name: string; count: number }[]; note: string };
const rs = (p: number) => `₹${(p / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
const words = (s: string) => s.charAt(0).toUpperCase() + s.slice(1).replace(/_/g, ' ');

export function EveryKind({ write }: { write: boolean }) {
  const { Card, Pill, Toggle } = KIT; const [months, setMonths] = useState(3), [test, setTest] = useState(false), [q, setQ] = useState(''), [open, setOpen] = useState(''), [busy, setBusy] = useState(false), [msg, setMsg] = useState('');
  const r = useApi<All>(`/admin/money/collected?months=${months}&includeTest=${test}`), layers = useApi<{ layers: Record<string, { features?: Record<string, boolean> }> }>('/admin/config/layers'); const base = layers.data?.layers.base;
  if (r.error) return <Card title="Everything we collect"><Off r={r} /></Card>;
  if (!r.data) return <p className="loading">Loading…</p>;
  const d = r.data, sum = (k: 'orders' | 'collected' | 'refunded' | 'kept' | 'gst') => d.kinds.reduce((n, x) => n + x[k], 0), bad = d.checks.filter(c => c.count), word = q.trim().toLowerCase(), shown = d.kinds.filter(k => `${k.name} ${k.priceBy}`.toLowerCase().includes(word));
  const groups = d.services.map(s => ({ ...s, items: word && !words(s.section).toLowerCase().includes(word) ? s.items.filter(i => i.name.toLowerCase().includes(word)) : s.items })).filter(s => s.items.length), all = d.kinds.length + d.services.reduce((n, s) => n + s.prices, 0);
  const flip = async (k: Kind) => { if (!base || busy) return; setBusy(true); setMsg('');
    try { await api(`/admin/config/base?why=${encodeURIComponent('Changed on the Payments page')}`, { method: 'PUT', body: { ...base, features: { ...(base.features ?? {}), [k.switch]: !k.on } } }); setMsg(`${k.name}: ${k.on ? 'off' : 'on'}.`); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); r.reload(); layers.reload(); } };
  const file = (f: string) => { setMsg(''); downloadCsv(`/admin/finance/sales?months=${months}&includeTest=${test}&format=${f}`, `collected.${f}`).catch(e => setMsg((e as Error).message)); };
  return <div className="grid">
    <Card title="Everything we collect" extra={<div className="row wrap"><select aria-label="Time" value={months} onChange={e => setMonths(Number(e.target.value))}>{[1, 3, 12].map(m => <option key={m} value={m}>{m === 1 ? 'This month' : `${m} months`}</option>)}</select><label className="row small"><input type="checkbox" checked={test} onChange={e => setTest(e.target.checked)} /> Test payments too</label>{['xlsx', 'pdf'].map(f => <button key={f} className="btn sm ghost" onClick={() => file(f)}>{f === 'pdf' ? 'PDF' : 'Excel'}</button>)}</div>}>
      <div className="row wrap">{([['Collected', rs(sum('collected'))], ['Given back', rs(sum('refunded'))], ['LoopVib’s share', rs(sum('kept'))], ['GST in it', rs(sum('gst'))], ['Ads shown', rs(d.adsShown)]] as const).map(([k, v]) => <div key={k} className="grow"><small className="muted">{k}</small><div><b>{v}</b></div></div>)}</div>
      <p className="small muted">{all} things people can pay for: {d.kinds.length} kinds of payment here, and {all - d.kinds.length} single prices in the list below.</p>
      {!d.main ? <p className="note">All payments are off, so nobody can pay for any of these yet.</p> : null}
      <input className="mt mb" aria-label="Find a kind of payment" placeholder="Find: ticket, gift, job, sticker…" value={q} onChange={e => setQ(e.target.value)} />{msg ? <p className="small" role="status">{msg}</p> : null}
      <table className="tbl stack"><thead><tr><th>Kind of payment</th><th className="num">Paid</th><th className="num">Collected</th><th className="num">Given back</th><th className="num">Our share</th><th className="num">GST</th><th>Who sets the price</th><th>On</th></tr></thead><tbody>
        {shown.map(k => <tr key={k.kind}><td><b>{k.name}</b>{k.waiting ? <div className="small muted">{k.waiting} not finished</div> : null}</td><td className="num">{k.orders.toLocaleString('en-IN')}</td><td className="num">{rs(k.collected)}</td><td className="num">{rs(k.refunded)}</td><td className="num">{rs(k.kept)}</td>
          <td className="num">{rs(k.gst)}{d.gstOn && k.gstBps !== null ? <div className="small muted">{k.gstBps / 100}%</div> : null}</td><td>{k.priceBy}<div><a className="small" href={`#/${k.page}`}>{k.priceBy === 'LoopVib' ? 'Set the price' : 'Our share and rules'}</a></div></td>
          <td><Toggle label={k.name} on={k.on} disabled={!write || busy || !base} onClick={() => void flip(k)} /></td></tr>)}</tbody></table>
      {!shown.length ? <p className="empty">{groups.length ? 'Look in the price list below.' : 'Nothing with that name.'}</p> : null}<p className="note">{d.note.replace('Kept is', 'Our share is')}</p></Card>
    <Card title="LoopVib services: the prices in each group" extra={<div className="row wrap"><a className="btn sm ghost" href="#/myupi?tab=places">Prices by place</a><a className="btn sm" href="#/workpricing">Open the price list</a></div>}><table className="tbl"><thead><tr><th>Group</th><th className="num">Prices</th><th className="num">On sale</th></tr></thead><tbody>
      {groups.map(s => { const seen = open === s.section || !!word; return [<tr key={s.section}><td><button className="btn sm ghost" aria-expanded={seen} onClick={() => setOpen(open === s.section ? '' : s.section)}>{words(s.section)}</button></td><td className="num">{s.prices}</td><td className="num">{s.onSale}</td></tr>,
        ...(seen ? s.items.map(i => <tr key={i.code}><td>{i.name}{i.sold ? <span className="small muted"> · {i.sold} sold</span> : null}</td><td className="num">{i.price ? rs(i.price) : 'No price yet'}</td><td className="num">{i.on ? 'Yes' : 'No'}</td></tr>) : [])]; })}<tr><td><b>All</b></td><td className="num"><b>{d.services.reduce((n, s) => n + s.prices, 0)}</b></td><td className="num"><b>{d.services.reduce((n, s) => n + s.onSale, 0)}</b></td></tr></tbody></table></Card>
    <Card title="Do the books agree?" extra={<Pill tone={bad.length ? 'amber' : 'mint'}>{bad.length ? 'Please check' : 'Yes'}</Pill>}>{d.checks.map(c => <div key={c.name} className="frow"><div className="grow">{c.name}</div><b>{c.count}</b></div>)}
      <div className="row wrap mt"><a className="btn sm ghost" href="#/txmon">All transactions</a><a className="btn sm ghost" href="#/finance">Ledger</a><a className="btn sm ghost" href="#/refunds">Refunds</a><a className="btn sm ghost" href="#/taxdesk">GST rates and invoices</a><a className="btn sm ghost" href="#/recon">Match payments</a><a className="btn sm ghost" href="#/audit">Change history</a></div></Card>
  </div>;
}
