/* R67 settings health: settings that are missing, contradict each other or need something that isn't set up. Read-only.
   GET /admin/settings/health (config perm; features.settingsHealth, OFF). Keys are only "set up" or "not set up". */
import { KIT } from '../App';
import { useApi } from '../api';
import { Off, TurnOn } from '../TurnOn';
import { OneSettingHistory, SettingsCompare } from './SettingsCompare';
import { SwitchAgreement } from './CheckCards';
import { namesInWords } from '../plainWords';

type Row = { id: string; level: 'problem' | 'warning'; area: string; title: string; detail: string; where: string };
type Health = { at: number; problems: number; warnings: number; items: Row[] };

export function SettingsHealth() {
  const { Card, Pill } = KIT; const r = useApi<Health>('/admin/settings/health'); const d = r.data;
  if (!d) return <Card title="Settings health">{r.off ? <TurnOn k={r.off} title="Settings health" then={r.reload} /> : r.error ? <Off r={r} /> : <p className="muted">Checking…</p>}</Card>;
  return <>
    <Card title="Settings health" extra={<button className="btn sm ghost" onClick={r.reload}>Check again</button>}>
      <p className="small">{d.problems} to fix · {d.warnings} to know about · checked {new Date(d.at).toLocaleTimeString('en-IN', { timeZone: 'Asia/Kolkata', hour: '2-digit', minute: '2-digit' })}. Nothing is changed from here.</p>
      {!d.items.length ? <p className="muted">No missing or conflicting settings found.</p> : (
        <table><thead><tr><th>Level</th><th>What</th><th>Area</th><th>Fix it in</th></tr></thead>
          <tbody>{d.items.map(x => <tr key={x.id}><td><Pill tone={x.level === 'problem' ? 'red' : 'amber'}>{x.level === 'problem' ? 'Fix' : 'Know'}</Pill></td>
            <td><b>{namesInWords(x.title)}</b><br /><small className="muted">{namesInWords(x.detail)}</small></td><td>{x.area}</td><td>{x.where}</td></tr>)}</tbody></table>)}
    </Card>
    <SwitchAgreement />
    <SettingsCompare />
    <OneSettingHistory />
  </>;
}
