/* India-only §03 map zones (vibeloop4): polygon and radius zones on top of states/districts/PINs. Every save makes a new
   dataset version (rollback below); overlapping zones are allowed but listed with which one wins by priority. Preview a
   point to see which zones contain it — no zone means strict targeting treats the place as not eligible. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

export function ZoneShapes() {
  const { Card, Pill } = KIT;
  const v = useApi<any>('/admin/zone-shapes'); const hist = useApi<any>('/admin/zone-shapes/versions');
  const [f, setF] = useState<any>({ key: '', name: '', type: 'radius', centre: '', km: '5', polygon: '', priority: '50', state: '', reason: '' });
  const [pt, setPt] = useState(''); const [pv, setPv] = useState<any>(null); const [msg, setMsg] = useState<string | null>(null);
  const nums = (s: string) => s.split(',').map(x => Number(x.trim()));
  const reload = () => { v.reload(); hist.reload(); };
  const save = async () => {
    const body: any = { name: f.name, type: f.type, priority: Number(f.priority), state: f.state || null, reason: f.reason };
    if (f.type === 'radius') { body.centre = nums(f.centre); body.km = Number(f.km); }
    else body.polygon = f.polygon.split('\n').map((l: string) => nums(l)).filter((p: number[]) => p.length === 2 && p.every(n => !isNaN(n)));
    try { await api(`/admin/zone-shapes/${f.key}`, { method: 'PUT', body }); setMsg('Saved — new version'); reload(); } catch (e) { setMsg((e as Error).message); }
  };
  const del = async (k: string) => { const r = prompt(`Reason for deleting ${k}?`); if (!r) return; try { await api(`/admin/zone-shapes/${k}?reason=${encodeURIComponent(r)}`, { method: 'DELETE' }); reload(); } catch (e) { setMsg((e as Error).message); } };
  const preview = async () => { const [lat, lng] = nums(pt); try { setPv(await api('/admin/zone-shapes/preview', { method: 'POST', body: { lat, lng } })); } catch (e) { setMsg((e as Error).message); } };
  const rollback = async (ver: number) => { const r = prompt(`Reason for going back to version ${ver}?`); if (!r) return; try { await api(`/admin/zone-shapes/rollback/${ver}`, { method: 'POST', body: { reason: r } }); reload(); } catch (e) { setMsg((e as Error).message); } };
  const shapes = Object.entries<any>(v.data?.shapes ?? {});
  return <div className="grid">
    {msg ? <p className="small">{msg}</p> : null}
    <Card title={`Map zones (version ${v.data?.version ?? '—'})`}>
      {v.error ? <p className="muted">{v.error}</p> : !shapes.length ? <p className="muted">No map zones yet.</p> :
        <table><thead><tr><th>Key</th><th>Name</th><th>Shape</th><th>Priority</th><th>State</th><th /></tr></thead><tbody>
          {shapes.map(([k, s]) => <tr key={k}><td><code>{k}</code></td><td>{s.name}</td>
            <td className="small">{s.type === 'radius' ? `${s.km} km around ${s.centre.join(', ')}` : `${s.polygon.length}-point polygon`}</td>
            <td>{s.priority}</td><td>{s.state ?? '—'}</td><td><button className="btn sm ghost" onClick={() => del(k)}>Delete</button></td></tr>)}</tbody></table>}
      {v.data?.overlaps?.length ? <div className="mt"><b className="small">Overlaps (allowed — higher priority wins):</b>
        <ul className="small">{v.data.overlaps.map((o: any) => <li key={o.a + o.b}><Pill tone="amber">overlap</Pill> {o.a} ↔ {o.b} · winner <b>{o.winner}</b></li>)}</ul></div> : null}
    </Card>
    <Card title="Add or change a zone">
      <div className="grid" style={{ gridTemplateColumns: 'repeat(auto-fit,minmax(200px,1fr))', gap: 10 }}>
        <label>Key<input value={f.key} onChange={e => setF({ ...f, key: e.target.value.toLowerCase() })} placeholder="dharmapuri-town" /></label>
        <label>Name<input value={f.name} onChange={e => setF({ ...f, name: e.target.value })} /></label>
        <label>Shape<select value={f.type} onChange={e => setF({ ...f, type: e.target.value })}><option value="radius">Radius (centre + km)</option><option value="polygon">Polygon</option></select></label>
        <label>Priority (0–100)<input type="number" value={f.priority} onChange={e => setF({ ...f, priority: e.target.value })} /></label>
        <label>State code (optional)<input value={f.state} onChange={e => setF({ ...f, state: e.target.value.toUpperCase() })} placeholder="TN" /></label>
        {f.type === 'radius' ? <><label>Centre "lat, lng"<input value={f.centre} onChange={e => setF({ ...f, centre: e.target.value })} placeholder="12.13, 78.16" /></label>
          <label>Radius km (0.2–200)<input value={f.km} onChange={e => setF({ ...f, km: e.target.value })} /></label></> :
          <label style={{ gridColumn: '1 / -1' }}>Polygon — one "lat, lng" per line (3–200 points, inside India)<textarea rows={5} value={f.polygon} onChange={e => setF({ ...f, polygon: e.target.value })} /></label>}
      </div>
      <div className="row mt" style={{ gap: 8 }}><input aria-label="Reason" placeholder="Reason (required)" value={f.reason} onChange={e => setF({ ...f, reason: e.target.value })} style={{ minWidth: 260 }} />
        <button className="btn prism" disabled={!f.key || !f.name || f.reason.trim().length < 3} onClick={save}>Save zone</button></div>
    </Card>
    <Card title="Preview a place">
      <div className="row" style={{ gap: 8 }}><input aria-label="Point" placeholder="lat, lng" value={pt} onChange={e => setPt(e.target.value)} /><button className="btn sm prism" onClick={preview}>Check</button></div>
      {pv ? <p className="small mt">{!pv.inIndia ? 'Outside India.' : pv.zones.length ? <>In: {pv.zones.map((z: any) => `${z.name} (p${z.priority})`).join(', ')} — strict targeting uses <b>{pv.strictResult}</b>.</> : 'In no zone — strict targeting treats this place as not eligible.'}</p> : null}
    </Card>
    <Card title="Versions">
      {!hist.data?.items?.length ? <p className="muted">No versions yet.</p> : <table><thead><tr><th>Version</th><th>Action</th><th>Zones</th><th>By</th><th>Reason</th><th /></tr></thead><tbody>
        {hist.data.items.map((h: any) => <tr key={h.version}><td>v{h.version}{h.version === hist.data.current ? ' (current)' : ''}</td><td>{h.action}</td><td>{h.zones}</td><td className="small">{h.by}</td><td className="small">{h.reason}</td>
          <td>{h.version !== hist.data.current ? <button className="btn sm ghost" onClick={() => rollback(h.version)}>Restore</button> : null}</td></tr>)}</tbody></table>}
    </Card>
  </div>;
}
