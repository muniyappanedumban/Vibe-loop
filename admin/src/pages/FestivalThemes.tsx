/* C/30 Regional festival themes: what to show, when and where. The server (GET/PUT /admin/theme/campaigns, config) already applies the live one
   on top of the normal theme and takes it off at the end. A new row starts OFF. Saving writes the whole list, so it is read again first. */
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';
import { FESTIVALS, festRow, showDay, type FestTheme } from '../festivals';
import { FestivalYear } from './FestivalYear';
import { StateSeason } from './ListDesks';

const PATH = '/admin/theme/campaigns';
export function FestivalThemes() {
  const { Card, Pill } = KIT;
  const [rows, setRows] = useState<FestTheme[] | null>(null); const [zones, setZones] = useState<[string, string][]>([]); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [fest, setFest] = useState(FESTIVALS[0][0]); const [first, setFirst] = useState(''); const [last, setLast] = useState(''); const [where, setWhere] = useState<string[]>([]);
  const load = useCallback(async () => { try { setRows(await api<FestTheme[]>(PATH)); setZones(Object.entries(await api<Record<string, { name?: string }>>('/admin/zones')).map(([k, z]) => [k, z.name || k] as [string, string]).sort((a, b) => a[1].localeCompare(b[1]))); } catch (e) { setMsg((e as Error).message); } }, []);
  useEffect(() => { load(); }, [load]);
  const save = async (next: FestTheme[], done: string) => { setBusy(true); setMsg(null);
    try {
      const now = await api<FestTheme[]>(PATH);
      if (JSON.stringify(now) !== JSON.stringify(rows)) { setRows(now); setMsg('Someone else changed this list. It is up to date now; please try again.'); return; }
      setRows(await api<FestTheme[]>(PATH, { method: 'PUT', body: next })); setMsg(done); setFirst(''); setLast(''); setWhere([]);
    } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  if (!rows) return <Card title="Festival themes"><p className="muted" role="status">{msg ?? 'Loading…'}</p></Card>;
  const add = () => { const r = festRow(fest, first, last, where, rows.map(x => x.key)); if (typeof r === 'string') return setMsg(r); save([...rows, r], `${r.name} added, switched off.`); };
  const state = (r: FestTheme) => { const t = Date.now(); return r.enabled === false ? 'off' : t < r.startAt ? 'scheduled' : t < r.endAt ? 'live' : 'ended'; };
  return <><FestivalYear /><Card title="Festival themes made by hand">
    <p className="muted small">A festival theme adds its colours to Glow on the days you choose (India time), then the normal theme returns. If two are live in the same region, the one higher in the list shows.</p>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <table className="tbl"><thead><tr><th>Festival</th><th>Days</th><th>Regions</th><th>State</th><th /></tr></thead><tbody>
      {rows.map(r => <tr key={r.key}><td>{r.name ?? r.key}</td><td>{showDay(r.startAt)} to {showDay(r.endAt - 1)}</td><td className="small">{r.zones?.length ? r.zones.map(z => zones.find(x => x[0] === z)?.[1] ?? z).join(', ') : 'All India'}</td>
        <td><Pill tone={state(r) === 'live' ? 'mint' : 'violet'}>{state(r)}</Pill></td>
        <td><span className="row"><button className="btn sm" disabled={busy} onClick={() => save(rows.map(x => (x.key === r.key ? { ...x, enabled: r.enabled === false } : x)), `${r.name ?? r.key}: ${r.enabled === false ? 'on' : 'off'}`)}>{r.enabled === false ? 'Turn on' : 'Turn off'}</button>
          {r.enabled === false ? <button className="btn sm ghost" disabled={busy} onClick={() => save(rows.filter(x => x.key !== r.key), `${r.name ?? r.key} removed`)}>Remove</button> : null}</span></td></tr>)}
      {!rows.length ? <tr><td colSpan={5} className="muted small">No festival themes yet.</td></tr> : null}
    </tbody></table>
    <h4>Add a festival</h4>
    <div className="festform">
      <label className="lbl" htmlFor="fest-which">Festival</label>
      <div className="row"><select id="fest-which" value={fest} onChange={e => setFest(e.target.value)}>{FESTIVALS.map(f => <option key={f[0]} value={f[0]}>{f[1]}</option>)}</select>
        <span className="sw" title="The two colours this festival adds">{(FESTIVALS.find(f => f[0] === fest) ?? FESTIVALS[0]).slice(2).map(c => <i key={c} style={{ background: c }} />)}</span></div>
      <label className="lbl" htmlFor="fest-first">First day</label>
      <input id="fest-first" type="date" value={first} onChange={e => setFirst(e.target.value)} />
      <label className="lbl" htmlFor="fest-last">Last day</label>
      <input id="fest-last" type="date" value={last} min={first || undefined} onChange={e => setLast(e.target.value)} />
      <span className="lbl">Where</span>
      <div className="festwhere" role="group" aria-label="Regions for this festival">
        <label className="small"><input type="checkbox" checked={!where.length} onChange={() => setWhere([])} /> All India</label>
        {zones.filter(([, name]) => name !== 'All India').map(([k, name]) => <label key={k} className="small"><input type="checkbox" checked={where.includes(k)} onChange={() => setWhere(where.includes(k) ? where.filter(x => x !== k) : [...where, k])} /> {name}</label>)}
      </div>
      <span />
      <div className="row"><button className="btn sm prism" disabled={busy || !first || !last} onClick={add}>Add festival (starts switched off)</button>
        <span className="muted small">Days are India time. Switch it on in the list above when it is ready.</span></div>
    </div>
  </Card><StateSeason /></>;
}
