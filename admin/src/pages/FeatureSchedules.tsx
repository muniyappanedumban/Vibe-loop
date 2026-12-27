/* R114 port (from f97ae83db, owner 29 Nov "time based … apply instantly"): the admin page for EM-02-031 scheduled switches.
   GET/PUT /admin/feature-schedules (config perm, kept in the history; server refuses unknown and protected features, ≤ 100 rows, end after start).
   Times are India time. Each row turns one feature ON or OFF between two times, for everyone or only some zones. Feature names come from the
   server registry (plain features.* keys), not from /app-config. */
import { sure } from '../Ask';
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';
import { istToMs, msToIst, scheduleProblem, type Sched } from '../schedules';
import { codeWord } from '../plainWords';
import { areaSchedule, type Area } from '../areas';
import { PlannedWork } from './PlannedWork';

type Reg = { key: string; default: boolean; sensitivity?: string };

export function FeatureSchedules() {
  const { Card, Pill } = KIT;
  const [rows, setRows] = useState<Sched[] | null>(null); const [feats, setFeats] = useState<string[]>([]); const [zones, setZones] = useState<string[]>([]);
  const [names, setNames] = useState<Record<string, string>>({}); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = useCallback(async () => {
    try {
      setRows(await api<Sched[]>('/admin/feature-schedules'));
      const parts = (await api<{ items: Area[] }>('/admin/areas')).items.filter(a => !a.always);
      setNames(Object.fromEntries(parts.map(a => [areaSchedule(a.id), `Part of the app: ${a.name}`])));
      setFeats([...parts.map(a => areaSchedule(a.id)), ...(await api<Reg[]>('/admin/features/registry')).filter(r => !r.key.includes('.') && r.sensitivity !== 'protected').map(r => r.key).sort()]);   // protected ones can't be scheduled (server refuses)
      setZones(Object.keys(await api<Record<string, unknown>>('/admin/zones')).sort());
    } catch (e) { setMsg((e as Error).message); }
  }, []);
  useEffect(() => { load(); }, [load]);
  if (!rows) return <Card title="Scheduled switches"><p className="muted">{msg ?? 'Loading…'}</p></Card>;
  const up = (i: number, x: Partial<Sched>) => setRows(rows.map((y, j) => j === i ? { ...y, ...x } : y));
  const problem = scheduleProblem(rows, zones.length ? zones : undefined);
  const save = async () => { if (!await sure(`Save ${rows.length} schedule${rows.length === 1 ? '' : 's'}? Features will turn on and off by themselves at the set times.`)) return; setBusy(true); setMsg(null);
    try { setRows(await api<Sched[]>('/admin/feature-schedules', { method: 'PUT', body: rows })); setMsg('Saved and kept in the history: live at the set times.'); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const now = Date.now();
  return <div className="grid"><PlannedWork feats={feats.filter(f => !names[f])} /><Card title={`Scheduled switches (India time) · ${rows.length}`}>
    <p className="muted small">Turn a feature on or off between two times, for everyone or only some zones. When the time ends the normal switch value returns.
      Switches that protect people can't be scheduled, and emergency kill switches stay separate and instant.</p>
    <table className="tbl"><thead><tr><th>Name</th><th>Feature</th><th>Set to</th><th>From (IST)</th><th>Until (IST)</th><th>Zones</th><th>Note</th><th /></tr></thead><tbody>
      {rows.map((r, i) => { const live = r.startAt <= now && now < (r.endAt ?? Infinity);
        return <tr key={i}>
          <td><input aria-label={`Schedule ${i + 1} name`} value={r.key} maxLength={30} onChange={e => up(i, { key: e.target.value.toLowerCase() })} />{live ? <> <Pill tone="mint">live</Pill></> : null}</td>
          <td><select aria-label={`Schedule ${i + 1} feature`} value={r.feature} onChange={e => up(i, { feature: e.target.value })}>{feats.map(f => <option key={f} value={f}>{names[f] ?? codeWord(f)}</option>)}</select></td>
          <td><select aria-label={`Schedule ${i + 1} value`} value={r.on ? 'on' : 'off'} onChange={e => up(i, { on: e.target.value === 'on' })}><option value="on">ON</option><option value="off">OFF</option></select></td>
          <td><input aria-label={`Schedule ${i + 1} from`} type="datetime-local" value={msToIst(r.startAt)} onChange={e => up(i, { startAt: istToMs(e.target.value) ?? r.startAt })} /></td>
          <td><input aria-label={`Schedule ${i + 1} until`} type="datetime-local" value={msToIst(r.endAt)} onChange={e => up(i, { endAt: istToMs(e.target.value) })} /></td>
          <td><select multiple aria-label={`Schedule ${i + 1} zones (none = everyone)`} value={r.zones ?? []} onChange={e => up(i, { zones: Array.from(e.target.selectedOptions, o => o.value) })}>
            {[...new Set([...zones, ...(r.zones ?? [])])].map(z => <option key={z} value={z}>{zones.includes(z) ? z : `${z} (no such zone)`}</option>)}</select></td>
          <td><input aria-label={`Schedule ${i + 1} note`} value={r.note ?? ''} maxLength={200} onChange={e => up(i, { note: e.target.value })} /></td>
          <td><button className="btn sm ghost" disabled={busy} onClick={() => setRows(rows.filter((_, j) => j !== i))}>Remove</button></td></tr>; })}
      {!rows.length ? <tr><td colSpan={8} className="muted small">No scheduled switches.</td></tr> : null}
    </tbody></table>
    {problem ? <p className="small" role="status">{problem}</p> : null}
    <div className="row mt"><button className="btn sm ghost" disabled={busy || rows.length >= 100 || !feats.length} onClick={() => setRows([...rows, { key: `s${rows.length + 1}`, feature: feats[0], on: false, startAt: Date.now(), endAt: Date.now() + 3_600_000, zones: [], note: '' }])}>Add schedule</button>
      <button className="btn sm" disabled={busy || !!problem} onClick={save}>Save</button></div>
    {msg ? <p className="small" role="status">{msg}</p> : null}
  </Card></div>;
}
