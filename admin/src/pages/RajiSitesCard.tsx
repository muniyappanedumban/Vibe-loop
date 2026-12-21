// RAJI website helper (features.rjiSites, OFF): the websites RAJI may open, what it may do there, and the two limits. GET/PUT /admin/rji/sites.
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';

type Site = { host: string; name: string; read: boolean; fill: boolean; on: boolean; allowed: boolean };
type Doc = { items: Site[]; perDay: number | null; yesMin: number | null; note: string };
const num = (s: string) => (s.trim() === '' ? null : Number(s));

export default function RajiSitesCard() {
  const { Card, Pill } = KIT; const [d, setD] = useState<Doc | null>(null); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false); const [host, setHost] = useState(''); const [name, setName] = useState('');
  const load = useCallback(() => api<Doc>('/admin/rji/sites').then(setD).catch(e => setMsg((e as Error).message)), []);
  useEffect(() => { void load(); }, [load]);
  if (!d) return <Card title="Websites RAJI may use"><p>{msg || 'Loading…'}</p></Card>;
  const put = async (body: Partial<Omit<Doc, 'note'>>) => { setBusy(true); setMsg(''); try { setD(await api<Doc>('/admin/rji/sites', { method: 'PUT', body })); setMsg('Saved successfully.'); return true; } catch (e) { setMsg((e as Error).message); return false; } finally { setBusy(false); } };
  const set = (i: number, x: Partial<Site>) => put({ items: d.items.map((s, n) => (n === i ? { ...s, ...x } : s)) });
  const tick = (i: number, k: 'allowed' | 'read' | 'fill' | 'on') => <td><input type="checkbox" aria-label={`${d.items[i].host} ${k}`} checked={d.items[i][k]} disabled={busy || (k === 'on' && !d.items[i].allowed)} onChange={e => set(i, k === 'allowed' && !e.target.checked ? { allowed: false, on: false } : { [k]: e.target.checked })} /></td>;
  const limit = (k: 'perDay' | 'yesMin', label: string, max: number) => <label>{label} <input key={String(d[k])} className="narrow" type="number" min={1} max={max} defaultValue={d[k] ?? ''} placeholder="not set" disabled={busy} onBlur={e => num(e.target.value) !== d[k] && put({ [k]: num(e.target.value) })} /></label>;
  return <Card title="Websites RAJI may use" extra={<Pill tone="gray">switch: RAJI website helper</Pill>}>
    <p className="muted">{d.note}</p>
    <div className="row" style={{ gap: 12, flexWrap: 'wrap' }}>{limit('perDay', 'Pages a person may open in a day', 1000)}{limit('yesMin', "Minutes a person's yes counts", 1440)}</div>
    <p className="muted">While a limit is not set, that part does not work.</p>
    {d.items.length ? <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>Website</th><th>Its rules permit this</th><th>Read</th><th>Fill boxes</th><th>On</th><th /></tr></thead><tbody>{d.items.map((s, i) => <tr key={s.host}><td>{s.name}<br /><span className="muted">{s.host}</span></td>
      {tick(i, 'allowed')}{tick(i, 'read')}{tick(i, 'fill')}{tick(i, 'on')}<td><button type="button" className="btn sm ghost" disabled={busy} onClick={() => put({ items: d.items.filter((_, n) => n !== i) })}>Remove</button></td></tr>)}</tbody></table></div> : <p>No website yet.</p>}
    <div className="row" style={{ gap: 8, flexWrap: 'wrap' }}><input aria-label="website" placeholder="example.gov.in" value={host} onChange={e => setHost(e.target.value)} /><input aria-label="its name" placeholder="Name people see" value={name} onChange={e => setName(e.target.value)} />
      <button type="button" className="btn sm" disabled={busy || !host.trim() || !name.trim()} onClick={async () => { if (await put({ items: [...d.items, { host: host.trim(), name: name.trim(), read: true, fill: false, on: false, allowed: false }] })) { setHost(''); setName(''); } }}>Add</button> <span role="status">{msg}</span></div>
  </Card>;
}
