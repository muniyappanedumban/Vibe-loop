/* RAJI prices for an area or one person, and limits for the month (backend rji_limits.py, switch rjiPricesLimits OFF). Amounts are typed in rupees and kept in paise. */
import { PersonBox } from './PersonBox';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off, TurnOn } from '../TurnOn';

type P = { month?: number; quarter?: number; year?: number }; type Tiers = Record<string, P>;
const PAID = ['plus', 'pro', 'business']; const paise = (v: string) => (v.trim() ? Math.round(Number(v) * 100) : undefined);
type Limit = { month: Record<string, number>; voiceMin: number; docChars: number; atOnce: number };

function Row({ name, value, busy, save }: { name: string; value: Tiers; busy: boolean; save: (t: Tiers) => void }) {
  const set = (t: string, k: 'month' | 'quarter' | 'year', v: string) => save({ ...value, [t]: { ...value[t], [k]: paise(v) } });
  return <tr><td>{name}</td>{PAID.flatMap(t => (['month', 'quarter', 'year'] as const).map(k => <td key={t + k}><input className="narrow" type="number" min={1} aria-label={`${name} ${t} ${k}`} disabled={busy} defaultValue={value[t]?.[k] ? value[t]![k]! / 100 : ''} placeholder="usual"
    onBlur={e => paise(e.target.value) !== value[t]?.[k] && set(t, k, e.target.value)} /></td>))}</tr>;
}

export function RjiPrices() {
  const { Card } = KIT; const r = useApi<{ areas: Record<string, Tiers>; zones: string[]; on: boolean }>('/admin/rji/prices'); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const [area, setArea] = useState(''); const [uid, setUid] = useState(''); const [one, setOne] = useState<{ uid: string; prices: Tiers } | null>(null);
  const go = async (f: () => Promise<unknown>) => { setBusy(true); setMsg(''); try { await f(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const put = (areas: Record<string, Tiers>) => go(async () => { await api('/admin/rji/prices', { method: 'PUT', body: { areas } }); r.reload(); });
  if (!r.data) return <Card title="Prices by area and person">{r.error ? <Off r={r} /> : <p className="loading">Loading…</p>}</Card>;
  const head = <thead><tr><th />{PAID.flatMap(t => [<th key={t + 'm'}>{t} / month</th>, <th key={t + 'q'}>{t} / 3 months</th>, <th key={t + 'y'}>{t} / year</th>])}</tr></thead>;
  return <Card title="Prices by area and person">
    <p className="muted small">An empty box means the usual price. A person’s own price wins over the area’s.</p>{r.data.on ? null : <TurnOn k="rjiPricesLimits" title="RAJI prices by area and person" then={r.reload} />}
    <table className="tbl">{head}<tbody>{Object.entries(r.data.areas).map(([a, t]) => <Row key={a + JSON.stringify(t)} name={a} value={t} busy={busy} save={x => put({ ...r.data!.areas, [a]: x })} />)}</tbody></table>
    <div className="row"><input aria-label="area" placeholder="State code (TN) or zone" list="rji-zones" value={area} onChange={e => setArea(e.target.value.toUpperCase())} /><datalist id="rji-zones">{r.data.zones.map(z => <option key={z} value={z} />)}</datalist>
      <input className="narrow" type="number" min={1} aria-label="plus monthly price for the new area" placeholder="Plus ₹" id="rji-new" /><button className="btn sm" disabled={busy || !area.trim()} onClick={() => { const v = paise((document.getElementById('rji-new') as HTMLInputElement).value); if (v) void put({ ...r.data!.areas, [area.trim()]: { plus: { month: v } } }); else setMsg('Type a Plus price first.'); }}>Add area</button></div>
    <h4>One person</h4>
    <div className="row"><PersonBox aria-label="person id" placeholder="Name, @name or ID" value={uid} onChange={e => setUid(e.target.value)} /><button className="btn sm" disabled={busy || !uid.trim()} onClick={() => go(async () => setOne({ uid: uid.trim(), prices: (await api<{ prices: Tiers }>(`/admin/rji/prices/person/${encodeURIComponent(uid.trim())}`)).prices }))}>Open</button></div>
    {one ? <table className="tbl">{head}<tbody><Row key={one.uid + JSON.stringify(one.prices)} name={one.uid} value={one.prices} busy={busy} save={x => go(async () => setOne({ uid: one.uid, prices: (await api<{ prices: Tiers }>(`/admin/rji/prices/person/${encodeURIComponent(one.uid)}`, { method: 'PUT', body: x })).prices }))} /></tbody></table> : null}
    {msg ? <p className="note" role="alert">{msg}</p> : null}</Card>;
}

export function RjiLimits() {
  const { Card } = KIT; const r = useApi<{ on: boolean; limits: Record<string, Limit>; features: Record<string, string> }>('/admin/rji/limits'); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  if (!r.data) return <Card title="Limits for the month">{r.error ? <Off r={r} /> : <p className="loading">Loading…</p>}</Card>;
  const d = r.data, tiers = Object.keys(d.limits);
  const save = async (t: string, x: Partial<Limit>) => { setBusy(true); setMsg(''); try { await api('/admin/rji/limits', { method: 'PUT', body: { [t]: { ...d.limits[t], ...x } } }); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const cell = (t: string, name: string, v: number, on: (n: number) => void) => <td key={t}><input key={v} className="narrow" type="number" min={0} aria-label={`${t} ${name}`} disabled={busy} defaultValue={v || ''} placeholder="no limit" onBlur={e => Number(e.target.value || 0) !== v && on(Number(e.target.value || 0))} /></td>;
  return <Card title="Limits for the month"><p className="muted small">{d.on ? 'On.' : 'Off: only the daily limits count.'} Empty = no limit. Staff have none. People see what is left on their RAJI plan page.</p>
    <table className="tbl"><thead><tr><th />{tiers.map(t => <th key={t}>{t}</th>)}</tr></thead><tbody>
      {Object.entries(d.features).map(([f, name]) => <tr key={f}><td>{name}, a month</td>{tiers.map(t => cell(t, name, d.limits[t]!.month[f] ?? 0, n => void save(t, { month: { ...d.limits[t]!.month, [f]: n } })))}</tr>)}
      {([['voiceMin', 'Talking minutes a month'], ['docChars', 'Letters in one document'], ['atOnce', 'Answers being written at the same time']] as const).map(([k, name]) => <tr key={k}><td>{name}</td>{tiers.map(t => cell(t, name, d.limits[t]![k], n => void save(t, { [k]: n })))}</tr>)}
    </tbody></table>{msg ? <p className="note" role="alert">{msg}</p> : null}</Card>;
}
