/* Burn Rate (backend/app/burn_rate.py): money out, money in and how long the money in the bank lasts. Figures come from the typed bills and the books only. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { rupees, todayIST } from '../financeHome';
import { Off } from '../TurnOn';

type Row = { month: string; running: boolean; bills: number; fees: number; out: number; in: number; burn: number };
type Data = { months: Row[]; cash: number | null; asOf: string | null; v: number; average: { months: number; out: number | null; in: number | null; burn: number | null; runway: number | null } };
const name = (m: string) => new Date(`${m}-15T00:00:00Z`).toLocaleDateString('en-IN', { month: 'long', year: 'numeric', timeZone: 'Asia/Kolkata' });

export function BurnRate() {
  const { Card } = KIT; const r = useApi<Data>('/admin/finance/burn-rate'); const write = (useApi<{ perms: string[] }>('/admin/me/permissions').data?.perms ?? []).includes('finance.write');
  const [cash, setCash] = useState(''), [day, setDay] = useState(todayIST(Date.now())), [busy, setBusy] = useState(false), [msg, setMsg] = useState('');
  const d = r.data; useEffect(() => { if (d?.cash != null) { setCash(String(d.cash / 100)); setDay(d.asOf ?? todayIST(Date.now())); } }, [d]);
  if (r.error) return <Card title="Burn Rate"><Off r={r} /></Card>;
  if (!d) return <p className="loading">Loading…</p>;
  const a = d.average, some = a.months > 0, gain = some && a.burn! <= 0;
  const save = async () => { setBusy(true); setMsg(''); try { await api('/admin/finance/burn-rate', { method: 'PUT', body: { cash: Math.round(Number(cash) * 100), asOf: day, v: d.v } }); setMsg('Saved successfully.'); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <div className="grid">
    <Card title="Each month, on average">
      <div className="burn-top"><div>Money out<b>{some ? rupees(a.out!) : '–'}</b></div><div>Money in<b>{some ? rupees(a.in!) : '–'}</b></div>
        <div>{gain ? 'Money gained' : 'Burn (out minus in)'}<b>{some ? rupees(Math.abs(a.burn!)) : '–'}</b></div>
        <div>Money lasts<b>{!some ? '–' : gain ? 'No burn' : a.runway == null ? 'Add bank balance' : `${a.runway} months`}</b></div></div>
      <p className="small muted">{some ? `Average of ${a.months} finished month${a.months > 1 ? 's' : ''} with bills typed in.` : 'Type in the bills of a finished month first. Then the figures show here.'} <a className="link" href="#/costs">Type in bills</a></p>
    </Card>
    <Card title="Money in the bank">
      <form className="row wrap" onSubmit={e => { e.preventDefault(); void save(); }}><label className="small">Rupees <input type="number" min={0} step={0.01} required value={cash} disabled={!write || busy} onChange={e => setCash(e.target.value)} /></label>
        <label className="small">On this day <input type="date" required max={todayIST(Date.now())} value={day} disabled={!write || busy} onChange={e => setDay(e.target.value)} /></label><button className="btn sm" disabled={!write || busy || !cash}>Save</button></form>
      {msg ? <p className="small" role="status">{msg}</p> : null}
    </Card>
    <Card title="Month by month"><table><thead><tr><th>Month</th><th className="num">Bills</th><th className="num">Payment fees</th><th className="num">Money in</th><th className="num">Burn</th></tr></thead>
      <tbody>{d.months.map(x => <tr key={x.month}><td>{name(x.month)}{x.running ? ' (so far)' : ''}</td><td className="num">{x.bills ? rupees(x.bills) : 'No bills typed'}</td><td className="num">{rupees(x.fees)}</td><td className="num">{rupees(x.in)}</td><td className="num">{x.bills ? rupees(x.burn) : '–'}</td></tr>)}</tbody></table></Card>
  </div>;
}
