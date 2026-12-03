/* C/30 Regional festival themes: what to show, when and where. The server (GET/PUT /admin/theme/campaigns, config) already applies the live one
   on top of the normal theme and takes it off at the end. A new row starts OFF. Saving writes the whole list, so it is read again first. */
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';
import { FESTIVALS, festRow, showDay, type FestTheme } from '../festivals';

const PATH = '/admin/theme/campaigns';
export function FestivalThemes() {
  const { Card, Pill } = KIT;
  const [rows, setRows] = useState<FestTheme[] | null>(null); const [zones, setZones] = useState<string[]>([]); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [fest, setFest] = useState(FESTIVALS[0][0]); const [first, setFirst] = useState(''); const [last, setLast] = useState(''); const [where, setWhere] = useState<string[]>([]);
  const load = useCallback(async () => { try { setRows(await api<FestTheme[]>(PATH)); setZones(Object.keys(await api<Record<string, unknown>>('/admin/zones')).sort()); } catch (e) { setMsg((e as Error).message); } }, []);
  useEffect(() => { load(); }, [load]);
  const save = async (next: FestTheme[], done: string) => { setBusy(true); setMsg(null);
    try {
      const now = await api<FestTheme[]>(PATH);
      if (JSON.stringify(now) !== JSON.stringify(rows)) { setRows(now); setMsg('Someone else changed this list. It is up to date now; please try again.'); return; }
      setRows(await api<FestTheme[]>(PATH, { method: 'PUT', body: JSON.stringify(next) })); setMsg(done); setFirst(''); setLast(''); setWhere([]);
    } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  if (!rows) return <Card title="Festival themes"><p className="muted" role="status">{msg ?? 'Loading…'}</p></Card>;
  const add = () => { const r = festRow(fest, first, last, where, rows.map(x => x.key)); if (typeof r === 'string') return setMsg(r); save([...rows, r], `${r.name} added, switched off.`); };
  const state = (r: FestTheme) => { const t = Date.now(); return r.enabled === false ? 'off' : t < r.startAt ? 'scheduled' : t < r.endAt ? 'live' : 'ended'; };
  return <Card title="Festival themes">
    <p className="muted small">A festival theme adds its colours to Glow on the days you choose (India time), then the normal theme returns. If two are live in the same region, the one higher in the list shows.</p>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <table className="tbl"><thead><tr><th>Festival</th><th>Days</th><th>Regions</th><th>State</th><th /></tr></thead><tbody>
      {rows.map(r => <tr key={r.key}><td>{r.name ?? r.key}</td><td>{showDay(r.startAt)} to {showDay(r.endAt - 1)}</td><td className="small">{r.zones?.length ? r.zones.join(', ') : 'All India'}</td>
        <td><Pill tone={state(r) === 'live' ? 'mint' : 'violet'}>{state(r)}</Pill></td>
        <td><span className="row"><button className="btn sm" disabled={busy} onClick={() => save(rows.map(x => (x.key === r.key ? { ...x, enabled: r.enabled === false } : x)), `${r.name ?? r.key}: ${r.enabled === false ? 'on' : 'off'}`)}>{r.enabled === false ? 'Turn on' : 'Turn off'}</button>
          {r.enabled === false ? <button className="btn sm ghost" disabled={busy} onClick={() => save(rows.filter(x => x.key !== r.key), `${r.name ?? r.key} removed`)}>Remove</button> : null}</span></td></tr>)}
      {!rows.length ? <tr><td colSpan={5} className="muted small">No festival themes yet.</td></tr> : null}
    </tbody></table>
    <h4>Add a festival</h4>
    <div className="row" style={{ flexWrap: 'wrap', gap: 10 }}>
      <label className="small">Festival <select value={fest} onChange={e => setFest(e.target.value)}>{FESTIVALS.map(f => <option key={f[0]} value={f[0]}>{f[1]}</option>)}</select></label>
      <label className="small">First day <input type="date" value={first} onChange={e => setFirst(e.target.value)} /></label>
      <label className="small">Last day <input type="date" value={last} onChange={e => setLast(e.target.value)} /></label>
      <label className="small">Regions (none = all India) <select multiple value={where} onChange={e => setWhere([...e.target.selectedOptions].map(o => o.value))}>{zones.map(z => <option key={z}>{z}</option>)}</select></label>
      <button className="btn sm" disabled={busy} onClick={add}>Add, switched off</button>
    </div>
  </Card>;
}
