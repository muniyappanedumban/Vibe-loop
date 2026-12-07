/* R67: two saved versions of a settings layer side by side. Read-only: GET /admin/config/layers and /admin/config/{layer}/history (secrets come hidden).
   Shown on Settings health, so it is there only while features.settingsHealth is ON. */
import { useState } from 'react';
import { KIT } from '../App';
import { useApi } from '../api';
import { diff } from '../settingsDiff';

type Hist = { version: number; action: string; by: string; at: number; before: unknown; after: unknown };
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
const MAX = 300;

export function SettingsCompare() {
  const { Card } = KIT; const [layer, setLayer] = useState('base'); const [pick, setPick] = useState<[string, string] | null>(null);
  const layers = useApi<{ layers: Record<string, unknown> }>('/admin/config/layers');
  const names = Object.keys(layers.data?.layers ?? { base: 0 }).sort((a, b) => a === 'base' ? -1 : b === 'base' ? 1 : a.localeCompare(b));
  return (
    <Card title="Compare two versions" extra={<select aria-label="Settings layer" value={layer} onChange={e => { setLayer(e.target.value); setPick(null); }}>{names.map(n => <option key={n} value={n}>{n === 'base' ? 'Everyone (base)' : n}</option>)}</select>}>
      <Versions key={layer} layer={layer} pick={pick} setPick={setPick} />
    </Card>
  );
}

function Versions({ layer, pick, setPick }: { layer: string; pick: [string, string] | null; setPick: (p: [string, string]) => void }) {
  const r = useApi<Hist[]>(`/admin/config/${encodeURIComponent(layer)}/history`); const h = r.data;
  if (!h) return <p className="muted" role={r.error ? 'alert' : undefined}>{r.error ?? 'Loading…'}</p>;
  if (!h.length) return <p className="muted">No saved changes for this layer yet.</p>;
  const oldest = h[h.length - 1];
  const all = [...h.map(x => ({ id: String(x.version), label: `v${x.version} · ${when(x.at)} · ${x.by}`, value: x.after })), { id: 'first', label: `Before v${oldest.version}`, value: oldest.before }];
  const [a, b] = pick ?? [all[1].id, all[0].id]; const of = (id: string) => all.find(x => x.id === id) ?? all[0];
  const rows = diff(of(a).value, of(b).value);
  const choose = (label: string, v: string, set: (id: string) => void) => <label className="small">{label} <select value={v} onChange={e => set(e.target.value)}>{all.map(x => <option key={x.id} value={x.id}>{x.label}</option>)}</select></label>;
  return <>
    <div className="row">{choose('First', a, id => setPick([id, b]))}{choose('Second', b, id => setPick([a, id]))}</div>
    {!rows.length ? <p className="muted" role="status">No visible difference between these two. Hidden values are not compared.</p> : <>
      <p className="small" role="status">{rows.length} {rows.length === 1 ? 'setting differs' : 'settings differ'}{rows.length > MAX ? `; the first ${MAX} are shown` : ''}.</p>
      <table><thead><tr><th>Setting</th><th>First</th><th>Second</th></tr></thead>
        <tbody>{rows.slice(0, MAX).map(x => <tr key={x.path}><th scope="row">{x.path}</th><td style={{ overflowWrap: 'anywhere' }}>{x.a}</td><td style={{ overflowWrap: 'anywhere' }}>{x.b}</td></tr>)}</tbody></table></>}
  </>;
}
