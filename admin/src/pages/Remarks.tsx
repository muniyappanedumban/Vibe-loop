/* Owner 29 Nov: "remarks given that also show for apps". A short note per screen or feature that the app shows where that
   screen/feature is off or limited (Gate screen, NotReady banners). Stored in the config layers (`remarks`), so a note
   can be for everyone (base) or only one country, zone (location), slab (plan) or language — same as every switch. */
import { useEffect, useMemo, useState } from 'react';
import { KIT } from '../App';
import { api, API_URL } from '../api';

type Layers = { version: number; layers: Record<string, any> };

export function Remarks() {
  const { Card } = KIT;
  const [ly, setLy] = useState<Layers | null>(null); const [layer, setLayer] = useState('base'); const [keys, setKeys] = useState<{ screens: string[]; features: string[] }>({ screens: [], features: [] });
  const [kind, setKind] = useState<'screens' | 'features'>('screens'); const [q, setQ] = useState(''); const [draft, setDraft] = useState<Record<string, string>>({}); const [msg, setMsg] = useState<string | null>(null);
  const load = () => api<Layers>('/admin/config/layers').then(setLy).catch(e => setMsg((e as Error).message));
  useEffect(() => { load(); fetch(API_URL + '/app-config').then(r => r.json()).then(c => setKeys({ screens: Object.keys(c.screens ?? {}).sort(), features: Object.keys(c.features ?? {}).sort() })).catch(() => {}); }, []);
  const cur: Record<string, string> = useMemo(() => ly?.layers?.[layer]?.remarks?.[kind] ?? {}, [ly, layer, kind]);
  useEffect(() => setDraft(cur), [cur]);
  const layerKeys = useMemo(() => ['base', ...Object.keys(ly?.layers ?? {}).filter(k => k !== 'base').sort()], [ly]);
  const save = async () => {
    const existing = { ...(ly?.layers?.[layer] ?? {}) }; const clean = Object.fromEntries(Object.entries(draft).filter(([, v]) => v.trim()).map(([k, v]) => [k, v.trim()]));
    const remarks = { ...(existing.remarks ?? {}), [kind]: clean };
    try { await api(`/admin/config/${encodeURIComponent(layer)}`, { method: 'PUT', body: { ...existing, remarks } }); setMsg('Saved — apps pick it up on their next config refresh'); load(); }
    catch (e) { setMsg((e as Error).message); }
  };
  const list = (kind === 'screens' ? keys.screens : keys.features).filter(k => !q || k.toLowerCase().includes(q.toLowerCase()));
  if (!ly) return <Card title="Remarks"><p className="muted">{msg ?? 'Loading…'}</p></Card>;
  return (
    <div className="grid">
      <Card title="Remarks shown in the apps">
        <p className="note">Write what people see when a screen or feature is off or limited — e.g. “Coming to Tamil Nadu in January” or “Paused for maintenance until 6 pm”. Up to 280 characters. Leave empty for the standard message.</p>
        <div className="row">
          <label>Who sees it <select value={layer} onChange={e => setLayer(e.target.value)}>{layerKeys.map(k => <option key={k} value={k}>{k === 'base' ? 'Everyone (base)' : k}</option>)}</select></label>
          <label>For <select value={kind} onChange={e => setKind(e.target.value as any)}><option value="screens">Screens</option><option value="features">Features</option></select></label>
          <input placeholder="Filter" value={q} onChange={e => setQ(e.target.value)} />
        </div>
        <p className="note">To target a country, zone (location), slab (plan) or language, first create that layer in Switchboard; it then appears in “Who sees it”.</p>
        <table><thead><tr><th>{kind === 'screens' ? 'Screen' : 'Feature'}</th><th>Remark</th></tr></thead><tbody>
          {list.map(k => <tr key={k}><td className="mono">{k}</td><td><input style={{ width: '100%' }} maxLength={280} value={draft[k] ?? ''} placeholder="(standard message)" onChange={e => setDraft({ ...draft, [k]: e.target.value })} /></td></tr>)}
        </tbody></table>
        {msg ? <p className="small">{msg}</p> : null}
        <button className="btn prism mt" onClick={save}>Save remarks for {layer}</button>
      </Card>
    </div>
  );
}
