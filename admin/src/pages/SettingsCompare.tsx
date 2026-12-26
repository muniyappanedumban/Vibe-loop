/* R67: two saved versions of a settings layer side by side. Read-only: GET /admin/config/layers and /admin/config/{layer}/history (secrets come hidden).
   Shown on Settings health, so it is there only while features.settingsHealth is ON. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { diff, plainPath, show } from '../settingsDiff';
import { canUndo, changedPaths, historyOf, withValue, type LayerHist, type OneChange } from '../settingHistory';
import { tagLike, was } from '../settingsTag';
import { sure } from '../Ask';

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

/** Puts one setting back to what it was before a change; the rest of the group stays as it is. cur: that group of settings, as loaded. */
export const putBack = (layer: string, path: string, c: OneChange, cur: object): Promise<unknown> => {
  const q = was(cur); return api(`/admin/config/${encodeURIComponent(layer)}${q}${q ? '&' : '?'}why=${encodeURIComponent(`Undo: ${path} back to before change ${c.version}`.slice(0, 300))}`, { method: 'PUT', body: tagLike(withValue(cur, c.keys, c.was), cur) });
};
/** UX 46: one setting's history in one layer, newest first, each change with one-tap Undo (that setting only goes back; the rest stays). */
export function SettingHistory({ layer, path }: { layer: string; path: string }) {
  const h = useApi<LayerHist[]>(`/admin/config/${encodeURIComponent(layer)}/history`); const layers = useApi<{ layers: Record<string, object> }>('/admin/config/layers');
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  if (!h.data || !layers.data) return <p className="muted" role={h.error || layers.error ? 'alert' : 'status'}>{h.error ?? layers.error ?? 'Loading…'}</p>;
  const rows = historyOf(h.data, path);
  const undo = async (c: OneChange) => {
    if (!await sure(`Put "${plainPath(path)}" back to ${show(c.was)}, as it was before change ${c.version}? Only this setting changes. It is kept in the history and can be undone too.`)) return;
    setBusy(true); setMsg('');
    try {
      await putBack(layer, path, c, layers.data!.layers[layer] ?? {});
      setMsg('Saved successfully. It is back.'); dispatchEvent(new Event('vl-settings')); h.reload(); layers.reload();
    } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  return <>{msg ? <p className="small" role="status">{msg}</p> : null}
    {!rows.length ? <p className="muted">No saved change of this setting for {layer === 'base' ? 'everyone' : layer}. The history keeps the last 50 saves of each group.</p> :
    <table><thead><tr><th>When (IST)</th><th>Who</th><th>Was</th><th>Became</th><th /></tr></thead><tbody>
      {rows.map((c, i) => <tr key={c.version}><td>{when(c.at)}<div className="small muted">change {c.version}{c.action && c.action !== 'set' ? ` · ${c.action}` : ''}</div></td><td>{c.by}</td>
        <td className="muted" style={{ overflowWrap: 'anywhere' }}>{show(c.was)}</td><td style={{ overflowWrap: 'anywhere' }}><b>{show(c.now)}</b>{i === 0 ? <div className="small muted">what it is now</div> : null}</td>
        <td className="r">{canUndo(c) ? <button className="btn sm ghost" disabled={busy} onClick={() => void undo(c)} aria-label={`Undo change ${c.version}: put back ${show(c.was)}`}>Undo</button> : <small className="muted">hidden value</small>}</td></tr>)}
    </tbody></table>}</>;
}

/** UX 46: pick a group and a setting, see only its changes. */
export function OneSettingHistory() {
  const { Card } = KIT; const [layer, setLayer] = useState('base'); const [path, setPath] = useState('');
  const layers = useApi<{ layers: Record<string, unknown> }>('/admin/config/layers'); const h = useApi<LayerHist[]>(`/admin/config/${encodeURIComponent(layer)}/history`);
  const names = Object.keys(layers.data?.layers ?? { base: 0 }).sort((a, b) => a === 'base' ? -1 : b === 'base' ? 1 : a.localeCompare(b));
  const paths = h.data ? changedPaths(h.data) : [];
  return <Card title="History of one setting" extra={<div className="row"><select aria-label="Settings group" value={layer} onChange={e => { setLayer(e.target.value); setPath(''); }}>{names.map(n => <option key={n} value={n}>{n === 'base' ? 'Everyone (base)' : n}</option>)}</select>
    <select aria-label="Setting" value={path} onChange={e => setPath(e.target.value)}><option value="">Choose a setting ({paths.length})</option>{paths.map(p => <option key={p} value={p}>{plainPath(p)}</option>)}</select></div>}>
    {path ? <SettingHistory key={layer + path} layer={layer} path={path} /> : <p className="muted small">Every change of the chosen setting, who made it and when. Undo puts back only that setting.</p>}
  </Card>;
}
