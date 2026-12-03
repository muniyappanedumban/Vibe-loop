/* What VibeLoop itself costs: bills staff type in per month, beside the spend recorded per call. GET /admin/costs, PUT /admin/costs/{month} */
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';

type Month = { month: string; bills: { service: string; amount: number }[]; total: number; budget: number | null; over: boolean; v: number };
type Data = { now: string; months: Month[]; measured: { service: string; spend: number; cap: number | null; callsToday: number }[] };
type Row = { service: string; rupees: string };
const inr = (p: number) => `₹${(p / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
const name = (m: string) => new Date(`${m}-15T00:00:00Z`).toLocaleDateString('en-IN', { month: 'long', year: 'numeric', timeZone: 'Asia/Kolkata' });

export function Costs() {
  const { Card, Pill } = KIT;
  const [d, setD] = useState<Data | null>(null); const [month, setMonth] = useState(''); const [rows, setRows] = useState<Row[]>([]); const [budget, setBudget] = useState(''); const [v, setV] = useState(0);
  const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const open = (x: Data, key: string) => { const m = x.months.find(i => i.month === key); setMonth(key); setV(m?.v ?? 0); setBudget(m?.budget ? String(m.budget / 100) : '');
    setRows(m?.bills.length ? m.bills.map(b => ({ service: b.service, rupees: String(b.amount / 100) })) : [{ service: '', rupees: '' }]); };
  const load = useCallback(async (key?: string) => { try { const x = await api<Data>('/admin/costs'); setD(x); open(x, key || x.now); } catch (e) { setMsg((e as Error).message); } }, []);
  useEffect(() => { load(); }, [load]);
  if (!d) return <Card title="What VibeLoop costs"><p className="muted" role="status">{msg ?? 'Loading…'}</p></Card>;
  const set = (i: number, r: Partial<Row>) => setRows(rows.map((x, n) => n === i ? { ...x, ...r } : x));
  const save = async () => { setBusy(true); setMsg(null); try {
    await api(`/admin/costs/${month}`, { method: 'PUT', body: { v, budget: budget ? Math.round(Number(budget) * 100) : null, bills: rows.filter(r => r.service.trim()).map(r => ({ service: r.service, amount: Math.round(Number(r.rupees || 0) * 100) })) } });
    setMsg('Saved'); await load(month); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <>
    <Card title="Bills of a month">
      <p className="muted small">Type in what each supplier charged. Nothing is read from a supplier’s account and nothing is paid from here.</p>
      {msg ? <p className="small" role="status">{msg}</p> : null}
      <form onSubmit={e => { e.preventDefault(); save(); }}>
        <div className="row"><label className="small">Month <input type="month" max={d.now} value={month} onChange={e => e.target.value && open(d, e.target.value)} required /></label>
          <label className="small">Budget in rupees (empty = none) <input type="number" min={1} step={0.01} value={budget} onChange={e => setBudget(e.target.value)} /></label></div>
        {rows.map((r, i) => <div className="row" key={i}><input className="grow" aria-label={`Service ${i + 1}`} placeholder="Service, for example Servers" minLength={2} maxLength={60} required={!!r.rupees} value={r.service} onChange={e => set(i, { service: e.target.value })} />
          <input type="number" min={0} step={0.01} aria-label={`Rupees for service ${i + 1}`} placeholder="Rupees" value={r.rupees} onChange={e => set(i, { rupees: e.target.value })} required={!!r.service.trim()} />
          <button type="button" className="btn sm" onClick={() => setRows(rows.filter((_, n) => n !== i))}>Remove</button></div>)}
        <div className="row"><button type="button" className="btn sm" disabled={rows.length >= 50} onClick={() => setRows([...rows, { service: '', rupees: '' }])}>Add a service</button><button className="btn sm prism" disabled={busy}>Save</button></div>
      </form>
    </Card>
    <Card title="Months">{!d.months.length ? <p className="muted">No bills yet.</p> : <table><thead><tr><th>Month</th><th className="num">Bills</th><th className="num">Budget</th><th></th><th></th></tr></thead>
      <tbody>{d.months.map(m => <tr key={m.month}><td>{name(m.month)}</td><td className="num">{inr(m.total)}</td><td className="num">{m.budget ? inr(m.budget) : 'None'}</td>
        <td>{m.over ? <Pill tone="red">Over budget</Pill> : null}</td><td><button className="btn sm" onClick={() => open(d, m.month)}>Open</button></td></tr>)}</tbody></table>}</Card>
    <Card title={`Recorded per call in ${name(d.now)}`}>
      <p className="muted small">What the app recorded for AI, messages and other outside services. A supplier’s bill usually covers the same calls, so this isn’t added to the bills.</p>
      {!d.measured.length ? <p className="muted">Nothing recorded this month.</p> : <table><thead><tr><th>Service</th><th className="num">This month</th><th className="num">Monthly limit</th><th className="num">Calls today</th></tr></thead>
        <tbody>{d.measured.map(m => <tr key={m.service}><td>{m.service}</td><td className="num">{inr(m.spend)}</td><td className="num">{m.cap ? inr(m.cap) : 'None'}</td><td className="num">{m.callsToday}</td></tr>)}</tbody></table>}</Card></>;
}
