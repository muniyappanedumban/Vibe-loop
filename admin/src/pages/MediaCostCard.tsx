/* What photos, videos and calls would cost a month: measured use x the prices staff type (backend media_costs.py, switch mediaCostModel OFF).
   GET /admin/media-costs/model?month=, GET/PUT /admin/media-costs/rates */
import { useState } from 'react';
import { KIT } from '../App';
import { ask } from '../Ask';
import { api, useApi } from '../api';
import { Off, TurnOn } from '../TurnOn';
import { GUESSES, PRICES, rateProblem, type Model, type Rates } from '../mediaCost';

const NAMES: Record<string, string> = { storage: 'Storage', traffic: 'Traffic', transcoding: 'Video sizes', turn: 'Call relay (TURN)', sfu: 'Group calls (SFU)', work: 'Films and 3D work' };
const inr = (p: number) => `₹${(p / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
export function MediaCostCard() {
  const { Card } = KIT; const rr = useApi<{ rates: Rates; on: boolean }>('/admin/media-costs/rates'); const [month, setMonth] = useState('');
  const m = useApi<Model>(rr.data?.on ? `/admin/media-costs/model${month ? `?month=${month}` : ''}` : null);
  const [t, setT] = useState<Partial<Rates>>({}); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const was = rr.data?.rates; if (!was) return rr.error ? <Card title="Media and call costs"><Off r={rr} /></Card> : null;
  if (!rr.data?.on) return <Card title="Media and call costs"><p className="muted small">What pictures, videos and calls cost to store and send. Traffic is counted only while this is on.</p><TurnOn k="mediaCostModel" title="Media and call costs" then={rr.reload} /></Card>;
  const now = { ...was, ...t }; const bad = rateProblem(now); const same = JSON.stringify(now) === JSON.stringify(was);
  const save = async () => { const reason = await ask('Where are these prices from? (5 letters or more)'); if (reason === null) return; setBusy(true); setMsg(null);
    try { await api('/admin/media-costs/rates', { method: 'PUT', body: { rates: now, was, reason } }); setT({}); setMsg('Saved successfully.'); rr.reload(); m.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const num = { width: 150, display: 'block' } as const;
  return <Card title="Media and call costs: an estimate">
    <p className="muted small">What LoopVib measured, times the prices you type from each supplier’s price page. Nothing is read from a supplier or paid. Not added to the bills above.</p>
    <label className="small">Month <input type="month" value={month} onChange={e => setMonth(e.target.value)} /></label>
    {m.data ? <table className="tbl" style={{ marginTop: 10 }}><thead><tr><th>Part</th><th>Measured</th><th>Price</th><th>Cost</th></tr></thead><tbody>
      {m.data.lines.map(l => <tr key={l.part}><td>{NAMES[l.part] ?? l.part}</td><td>{l.qty === null ? 'not counted (switch was off)' : `${l.qty.toLocaleString('en-IN')} ${l.unit}`}</td><td>{inr(l.price)} / {l.unit}</td><td>{l.cost === null ? '—' : inr(l.cost)}</td></tr>)}
      <tr><td><b>Total</b></td><td colSpan={2} className="muted small">Calls: {m.data.callMinutes.audio} voice min, {m.data.callMinutes.video} video min</td><td><b>{inr(m.data.total)}</b></td></tr></tbody></table>
      : m.error ? <Off r={m} /> : <p className="muted">Loading…</p>}
    <h4 style={{ margin: '14px 0 6px' }}>Prices (₹)</h4>
    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 14 }}>{PRICES.map(([k, l]) => <label key={k} className="small">{l}<input type="number" min={0} step={0.01} style={num} value={now[k] / 100} onChange={e => setT({ ...t, [k]: Math.round(Number(e.target.value) * 100) })} /></label>)}</div>
    <h4 style={{ margin: '14px 0 6px' }}>Guesses</h4>
    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 14, marginBottom: 12 }}>{GUESSES.map(([k, l, lo, hi]) => <label key={k} className="small">{l}<input type="number" min={lo} max={hi} style={num} value={now[k]} onChange={e => setT({ ...t, [k]: Number(e.target.value) })} /></label>)}</div>
    <button className="btn sm" disabled={busy || same || !!bad} onClick={() => void save()}>Save</button>{bad ? <p className="small" role="alert">{bad}</p> : msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
}
