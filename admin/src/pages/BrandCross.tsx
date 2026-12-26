/* Our brands show each other (backend brand_cross.py; switch brandCross, OFF). Part of Promotion Centre, Brands. A yes for each pair, with an end; numbers for each brand. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, downloadCsv, useApi } from '../api';
import { Off } from '../TurnOn';
import { PageActions } from '../PageHead';

type Pair = { from: string; to: string; fromName: string; toName: string; state: 'asked' | 'yes' | 'no' | 'ended'; until: number; note: string; askedBy: string; by: string; mayAnswer: boolean };
type D = { on: boolean; brands: { id: string; name: string; active: boolean }[]; apps: { id: string; name: string; brand: string }[]; pairs: Pair[] };
type Num = { from: string; to: string; fromName: string; toName: string; own: boolean; promotions: number; views: number; people: number; taps: number; completed: number; stayed: number };
const WORD = { asked: 'waiting for a yes', yes: 'yes', no: 'no', ended: 'ended' } as const;

export function BrandCross() {
  const { Card, Pill } = KIT; const r = useApi<D>('/admin/brand-cross'); const [days, setDays] = useState(30); const rep = useApi<{ rows: Num[] }>(`/admin/brand-cross/report?days=${days}`);
  const [f, setF] = useState({ from: '', to: '', note: '', days: '30' }); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  if (!r.data) return <Card title="Our brands show each other">{r.error ? <Off r={r} /> : <p className="loading">Loading…</p>}</Card>;
  const d = r.data, live = d.brands.filter(b => b.active);
  const go = async (fn: () => Promise<unknown>, ok: string) => { setBusy(true); setMsg(''); try { await fn(); setMsg(ok); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const act = (what: 'ask' | 'yes' | 'no', p: { from: string; to: string }, ok: string) => go(() => api(`/admin/brand-cross/${what}`, { method: 'POST', body: { from: p.from, to: p.to, days: Math.min(366, Math.max(1, Math.floor(+f.days) || 30)), note: f.note } }), ok);
  const pick = (k: 'from' | 'to', label: string) => <label className="small">{label} <select value={f[k]} onChange={e => setF({ ...f, [k]: e.target.value })}><option value="">Brand…</option>{live.map(b => <option key={b.id} value={b.id}>{b.name}</option>)}</select></label>;
  return <>
    <Card title="Our brands show each other" extra={<Pill tone={d.on ? 'mint' : 'gray'}>{d.on ? 'on' : 'off'}</Pill>}>
      <p className="muted small">A brand may show another one only after that brand said yes. The yes ends by itself, and taking it back stops the promotions at once. While this is on, a promotion of another brand's app or website needs a yes too.</p>
      <div className="row wrap">{pick('from', 'This brand')}{pick('to', 'would like to show')}<label className="small">Note (optional) <input value={f.note} maxLength={300} onChange={e => setF({ ...f, note: e.target.value })} /></label>
        <button className="btn sm" disabled={busy || !d.on || !f.from || !f.to || f.from === f.to} onClick={() => void act('ask', f, 'Asked')}>Ask</button></div>
      {d.pairs.length ? <><label className="small mt" style={{ display: 'block' }}>A yes is for this many days <input className="narrow" type="number" min={1} max={366} value={f.days} onChange={e => setF({ ...f, days: e.target.value })} /></label>
        <table className="tbl"><thead><tr><th>Shows</th><th>Brand shown</th><th>Answer</th><th /></tr></thead><tbody>{d.pairs.map(p => <tr key={p.from + p.to}><td>{p.fromName}</td><td>{p.toName}</td>
          <td><Pill tone={p.state === 'yes' ? 'mint' : 'gray'}>{WORD[p.state]}</Pill>{p.state === 'yes' ? <div className="small muted">until {new Date(p.until).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata' })}</div> : null}<div className="small muted">{p.by || p.askedBy}{p.note ? `: ${p.note}` : ''}</div></td>
          <td>{p.mayAnswer && d.on && p.state !== 'no' ? <button className="btn sm" disabled={busy} onClick={() => void act('yes', p, 'Saved successfully.')}>{p.state === 'yes' ? 'Make it longer' : 'Say yes'}</button> : null} {p.state !== 'no' && p.state !== 'ended' ? <button className="btn sm ghost" disabled={busy} onClick={() => void act('no', p, 'Stopped')}>{p.state === 'yes' ? 'Take it back' : 'Say no'}</button> : null}</td></tr>)}</tbody></table></> : <p className="muted small">Nobody has asked yet.</p>}
      <details className="mt"><summary className="small">Which brand each app belongs to</summary><div className="row wrap mt">{d.apps.map(a => <label key={a.id} className="small">{a.name} <select value={a.brand} disabled={busy} onChange={e => void go(() => api('/admin/brand-cross/apps', { method: 'PUT', body: { apps: { ...Object.fromEntries(d.apps.map(x => [x.id, x.brand])), [a.id]: e.target.value } } }), 'Saved successfully.')}><option value="">None</option>{live.map(b => <option key={b.id} value={b.id}>{b.name}</option>)}</select></label>)}</div></details>
      {msg ? <p className="note" role="status">{msg}</p> : null}
    </Card>
    <Card title="Results for each brand" extra={<><select aria-label="Days" value={days} onChange={e => setDays(+e.target.value)}>{[7, 30, 90].map(x => <option key={x} value={x}>{x} days</option>)}</select> <PageActions><button className="btn sm ghost" onClick={() => void go(() => downloadCsv(`/admin/brand-cross/report.csv?days=${days}`, 'brands.csv'), 'Downloaded')}>Download</button></PageActions></>}>
      {rep.error ? <Off r={rep} /> : !rep.data ? <p className="loading">Loading…</p> : !rep.data.rows.length ? <p className="muted small">No promotions of our own brands yet.</p> :
        <table className="tbl"><thead><tr><th>Shown by</th><th>Brand shown</th><th>Promotions</th><th>Views</th><th>People</th><th>Taps</th><th>Stayed</th></tr></thead><tbody>{rep.data.rows.map(x => <tr key={x.from + x.to}><td>{x.fromName}</td><td>{x.own ? 'itself' : x.toName}</td><td>{x.promotions}</td><td>{x.views}</td><td>{x.people}</td><td>{x.taps}</td><td>{x.stayed}</td></tr>)}</tbody></table>}
      <p className="muted small">Counted from what was really shown. “Stayed” is counted only while tap results are switched on in Settings.</p></Card></>;
}
