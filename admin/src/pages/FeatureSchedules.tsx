/* Owner 29 Nov "time based … apply instantly": admin page for the existing EM-02-031 scheduled switches
   (GET/PUT /admin/feature-schedules — the backend already applies them; this page was missing). Times are India time.
   Each row turns one feature ON or OFF between two times, for everyone or only some zones (locations). */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, API_URL } from '../api';

type Row = { key: string; feature: string; on: boolean; startAt: number; endAt?: number | null; zones?: string[]; note?: string };
const toIst = (ms?: number | null) => ms ? new Date(ms + 330 * 60_000).toISOString().slice(0, 16) : '';
const fromIst = (v: string) => v ? Date.parse(v + ':00Z') - 330 * 60_000 : null;

export function FeatureSchedules() {
  const { Card } = KIT;
  const [rows, setRows] = useState<Row[] | null>(null); const [feats, setFeats] = useState<string[]>([]); const [zones, setZones] = useState<string[]>([]); const [msg, setMsg] = useState<string | null>(null);
  const load = () => api<Row[]>('/admin/feature-schedules').then(setRows).catch(e => setMsg((e as Error).message));
  useEffect(() => { load(); fetch(API_URL + '/app-config').then(r => r.json()).then(c => setFeats(Object.keys(c.features ?? {}).sort())).catch(() => {});
    api<any>('/admin/zones').then(z => setZones(Object.keys(z?.zones ?? z ?? {}))).catch(() => {}); }, []);
  const up = (i: number, x: Partial<Row>) => setRows(r => r!.map((y, j) => j === i ? { ...y, ...x } : y));
  const save = () => api<Row[]>('/admin/feature-schedules', { method: 'PUT', body: rows }).then(r => { setRows(r); setMsg('Saved — live immediately for matching times'); }).catch(e => setMsg((e as Error).message));
  if (!rows) return <Card title="Scheduled switches"><p className="muted">{msg ?? 'Loading…'}</p></Card>;
  const now = Date.now();
  return (
    <div className="grid">
      <Card title="Scheduled switches (India time)">
        <p className="note">Turn a feature on or off between two times — for everyone, or only some zones. When the time ends the normal switch value returns. Emergency kill switches stay separate and instant. Prices that change by state, zone or date are set on the Price Book page (per-item rules), not here.</p>
        <table><thead><tr><th>Name</th><th>Feature</th><th>Set to</th><th>From (IST)</th><th>Until (IST)</th><th>Zones</th><th>Note</th><th /></tr></thead><tbody>
          {rows.map((r, i) => { const live = r.startAt <= now && now < (r.endAt ?? Infinity);
            return <tr key={i}><td><input value={r.key} onChange={e => up(i, { key: e.target.value.toLowerCase() })} style={{ width: 110 }} />{live ? <> <span className="pill mint">live</span></> : null}</td>
              <td><select value={r.feature} onChange={e => up(i, { feature: e.target.value })}>{feats.map(f => <option key={f}>{f}</option>)}</select></td>
              <td><select value={r.on ? 'on' : 'off'} onChange={e => up(i, { on: e.target.value === 'on' })}><option value="on">ON</option><option value="off">OFF</option></select></td>
              <td><input type="datetime-local" value={toIst(r.startAt)} onChange={e => up(i, { startAt: fromIst(e.target.value) ?? r.startAt })} /></td>
              <td><input type="datetime-local" value={toIst(r.endAt)} onChange={e => up(i, { endAt: fromIst(e.target.value) })} /></td>
              <td><input value={(r.zones ?? []).join(', ')} placeholder={zones.slice(0, 3).join(', ') || 'all'} onChange={e => up(i, { zones: e.target.value.split(',').map(z => z.trim()).filter(Boolean) })} style={{ width: 130 }} /></td>
              <td><input value={r.note ?? ''} maxLength={200} onChange={e => up(i, { note: e.target.value })} /></td>
              <td><button className="btn sm ghost" onClick={() => setRows(rows.filter((_, j) => j !== i))}>Remove</button></td></tr>; })}
        </tbody></table>
        <div className="row mt"><button className="btn sm ghost" onClick={() => setRows([...rows, { key: `s${rows.length + 1}`, feature: feats[0] ?? 'live', on: false, startAt: Date.now(), endAt: Date.now() + 3600_000, zones: [], note: '' }])}>Add schedule</button>
          <button className="btn prism" onClick={save}>Save</button></div>
        {msg ? <p className="small">{msg}</p> : null}
      </Card>
    </div>
  );
}
