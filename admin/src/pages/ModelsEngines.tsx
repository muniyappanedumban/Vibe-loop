/* 27 Dec Models and engines: one row per free model or program the platform can use. Present on this server or waiting, its switch,
   who may use it, where to open it. Read-only: nothing is fetched, installed or paid for here (GET /admin/models-engines, config.read). */
import { KIT } from '../App';
import { useApi } from '../api';
import { Off } from '../TurnOn';
import { whoLine, type Rule } from '../newParts';

type Row = { id: string; name: string; job: string; licence: string; source: string; group: string; switch: string; page: string; place: string; present: boolean; on: boolean;
  waits: string | null; rule: Rule | null; chosen?: boolean; size?: string; business?: boolean | null; studioOn?: boolean | null };
type Data = { at: number; present: number; total: number; paidOpen: boolean; servers: number; items: Row[] };
const GROUPS: [string, string][] = [['talk', 'RAJI talking models'], ['captions', 'Speech to words'], ['search', 'Search by meaning'], ['studio', 'Studio programs'], ['render', 'Video and sound'], ['magic', 'Magic tools'], ['phone', 'Files inside the app'], ['camera', 'Files for the camera'], ['indian', 'Indian languages'], ['voices', 'Voices']];
const PLACE: Record<string, string> = { server: 'server', phone: 'phone' };

export function ModelsEngines() {
  const { Card, Pill } = KIT; const r = useApi<Data>('/admin/models-engines'); const d = r.data;
  if (!d) return <Card title="Models and engines">{r.error ? <Off r={r} /> : <p className="muted" role="status">Checking the files on this server…</p>}</Card>;
  return <>
    <Card title="Models and engines" extra={<button className="btn sm ghost" onClick={r.reload}>Check again</button>}>
      <p className="small">{d.present} of {d.total} present on this server · {d.servers} own model server address{d.servers === 1 ? '' : 'es'} · paid AI lock <Pill tone={d.paidOpen ? 'red' : 'mint'}>{d.paidOpen ? 'open' : 'closed'}</Pill>.
        Every row is free to use for a business or LoopVib's own work. Nothing is downloaded or installed from here: the owner puts the files on the server at a release.</p>
      {GROUPS.map(([g, title]) => { const rows = d.items.filter(x => x.group === g); return !rows.length ? null : <div key={g} className="mt">
        <h3 className="small">{title}</h3>
        <table className="tbl"><thead><tr><th>Model or program</th><th>Job</th><th>On this {g === 'phone' ? 'phone' : 'server'}</th><th>Switch</th><th>Who may use it</th><th>Licence</th></tr></thead>
          <tbody>{rows.map(x => <tr key={x.id}>
            <td><b>{x.name}</b>{x.chosen ? <> <Pill tone="violet">chosen</Pill></> : null}{x.size ? <br /> : null}<small className="muted">{x.size}{x.source ? (x.size ? ' · ' : '') + x.source : ''}</small></td>
            <td>{x.job}</td>
            <td><Pill tone={x.present ? 'mint' : x.business === false ? 'red' : 'amber'}>{x.present ? 'present' : x.business === false ? 'not allowed' : 'waiting'}</Pill>
              {x.waits ? <><br /><small className="muted">{x.waits}</small></> : null}</td>
            <td><Pill tone={x.on ? 'mint' : 'gray'}>{x.on ? 'on' : 'off'}</Pill> <small className="muted">{x.switch}</small>{x.studioOn != null ? <><br /><small className="muted">Studio: {x.studioOn ? 'on' : 'off'}</small></> : null}</td>
            <td><small>{x.rule ? whoLine(x.rule) : 'Nobody yet (the switch decides)'}</small></td>
            <td><small>{x.licence}</small></td>
          </tr>)}</tbody></table>
        <p className="small muted">Open in: {[...new Set(rows.map(x => x.page))].join(', ')} · kept on the {PLACE[rows[0].place] ?? 'server'}.</p>
      </div>; })}
    </Card>
  </>;
}
