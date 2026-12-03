/* APPEAR-2 Appearance control: which light/dark/system modes Glow and Hush offer, whether they may differ,
   defaults, Hush chat wallpapers (kinds + curated presets) and the keyboard-look option — per config layer.
   Reads GET /admin/config/layers, writes PUT /admin/config/{layer} with the layer's other keys kept. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { With } from './SmallCards';
import { api, useApi } from '../api';

type Mode = 'light' | 'dark' | 'system' | 'schedule';
type Preset = { id: string; name: string; kind: string; color?: string; colors?: string[]; image?: string; tint?: string; tintOpacity?: number };
type Ap = { modes?: Partial<Record<'social' | 'chat', Mode[]>>; split?: boolean; defaults?: Partial<Record<'social' | 'chat', Mode>>;
  wallpapers?: { enabled?: boolean; kinds?: Record<string, boolean>; presets?: Preset[] }; keyboard?: { enabled?: boolean };
  amoled?: { enabled?: boolean }; schedule?: { from?: string; to?: string };
  colorStudio?: { enabled?: boolean }; sharedThemes?: { enabled?: boolean; maxPublished?: number } };
const MODES: Mode[] = ['light', 'dark', 'system', 'schedule'];
const KINDS = ['plain', 'color', 'gradient', 'photo', 'personal', 'dark', 'filter'];
const MOD = { social: 'Glow', chat: 'Hush' } as const;

export function AppearancePage() {
  const { Card } = KIT;
  const layers = useApi<{ layers: Record<string, any> }>('/admin/config/layers');
  const eff = useApi<{ appearance: Ap }>('/admin/config/preview');
  const [layer, setLayer] = useState('base');
  const [ap, setAp] = useState<Ap>({}); const [json, setJson] = useState(''); const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => { const a = layers.data?.layers?.[layer]?.appearance ?? {}; setAp(a); setJson(JSON.stringify(a.wallpapers?.presets ?? eff.data?.appearance?.wallpapers?.presets ?? [], null, 2)); }, [layers.data, layer, eff.data]);
  const base = eff.data?.appearance ?? {};
  const val = <K extends keyof Ap>(k: K): Ap[K] => (ap[k] ?? (base as any)[k]);
  const save = async () => {
    try {
      let presets: Preset[] | undefined; try { presets = JSON.parse(json); } catch { setMsg('Presets must be valid JSON'); return; }
      const next = { ...ap, wallpapers: { ...(ap.wallpapers ?? {}), presets } };
      await api(`/admin/config/${encodeURIComponent(layer)}`, { method: 'PUT', body: { ...(layers.data?.layers?.[layer] ?? {}), appearance: next } });
      layers.reload(); eff.reload(); setMsg('Saved — apps pick it up on their next config refresh');
    } catch (e) { setMsg((e as Error).message); }
  };
  const toggleMode = (mod: 'social' | 'chat', m: Mode) => {
    const cur = val('modes')?.[mod] ?? MODES; const n = cur.includes(m) ? cur.filter(x => x !== m) : [...cur, m];
    if (!n.length) return; setAp({ ...ap, modes: { ...(val('modes') ?? {}), [mod]: MODES.filter(x => n.includes(x)) } });
  };
  if (!layers.data) return <Card title="Appearance"><p className="muted">{layers.error ?? 'Loading…'}</p></Card>;
  const w = val('wallpapers') ?? {};
  return (
    <div className="grid">
      <Card title="Appearance — layer">
        <select value={layer} onChange={e => setLayer(e.target.value)}>{Object.keys(layers.data.layers).filter(k => !k.startsWith('lang:')).map(k => <option key={k}>{k}</option>)}</select>
        <p className="muted small">Country / zone / tier layers override base. Language layers can't change appearance.</p>
        {msg ? <p className="small">{msg}</p> : null}
      </Card>
      <Card title="Light / dark / system">
        {(['social', 'chat'] as const).map(mod => (
          <div key={mod} style={{ marginBottom: 10 }}>
            <b>{MOD[mod]}</b>{' '}
            {MODES.map(m => <label key={m} style={{ marginRight: 12 }}><input type="checkbox" checked={(val('modes')?.[mod] ?? MODES).includes(m)} onChange={() => toggleMode(mod, m)} /> {m}</label>)}
            {' '}default:{' '}
            <select value={val('defaults')?.[mod] ?? (mod === 'chat' ? 'system' : 'light')} onChange={e => setAp({ ...ap, defaults: { ...(val('defaults') ?? {}), [mod]: e.target.value as Mode } })}>
              {(val('modes')?.[mod] ?? MODES).map(m => <option key={m}>{m}</option>)}</select>
          </div>))}
        <label><input type="checkbox" checked={val('split') !== false} onChange={e => setAp({ ...ap, split: e.target.checked })} /> Let people use different looks for Glow and Hush (e.g. Glow light, Hush dark)</label><br />
        <label><input type="checkbox" checked={val('amoled')?.enabled !== false} onChange={e => setAp({ ...ap, amoled: { enabled: e.target.checked } })} /> Offer pure-black (AMOLED) dark</label><br />
        <span className="small">Night schedule (mode "schedule", phone time): dark from <input type="time" value={val('schedule')?.from ?? '19:00'} onChange={e => setAp({ ...ap, schedule: { ...(val('schedule') ?? {}), from: e.target.value } })} />
          {' '}to <input type="time" value={val('schedule')?.to ?? '07:00'} onChange={e => setAp({ ...ap, schedule: { ...(val('schedule') ?? {}), to: e.target.value } })} /></span><br />
        <label><input type="checkbox" checked={!!val('colorStudio')?.enabled} onChange={e => setAp({ ...ap, colorStudio: { enabled: e.target.checked } })} /> Personal colour studio (people pick their own Glow/Hush colours; WCAG AA enforced)</label><br />
        <label><input type="checkbox" checked={!!val('sharedThemes')?.enabled} onChange={e => setAp({ ...ap, sharedThemes: { ...(val('sharedThemes') ?? {}), enabled: e.target.checked } })} /> Shareable themes (share/import by code; reports go to Speak Up)</label>{' '}
        max per person <input type="number" min={0} max={100} value={val('sharedThemes')?.maxPublished ?? 10} style={{ width: 60 }} onChange={e => setAp({ ...ap, sharedThemes: { ...(val('sharedThemes') ?? {}), maxPublished: Number(e.target.value) } })} /><br />
        <label><input type="checkbox" checked={val('keyboard')?.enabled !== false} onChange={e => setAp({ ...ap, keyboard: { enabled: e.target.checked } })} /> Offer a keyboard look choice (iOS; Android follows the phone)</label>
      </Card>
      <Card title="Hush chat wallpapers">
        <label><input type="checkbox" checked={w.enabled !== false} onChange={e => setAp({ ...ap, wallpapers: { ...(ap.wallpapers ?? {}), enabled: e.target.checked } })} /> Wallpapers on</label>
        <div style={{ margin: '8px 0' }}>{KINDS.map(k => <label key={k} style={{ marginRight: 12 }}><input type="checkbox" checked={w.kinds?.[k] !== false}
          onChange={e => setAp({ ...ap, wallpapers: { ...(ap.wallpapers ?? {}), kinds: { ...(w.kinds ?? {}), [k]: e.target.checked } } })} /> {k}</label>)}</div>
        <p className="muted small">Presets (JSON, up to 40): kinds plain · color/dark {'{color}'} · gradient {'{colors:[2–3]}'} · photo {'{image:/media/…}'} · filter {'{image, tint, tintOpacity 0.05–0.8}'}. Upload images in Media first.</p>
        <textarea value={json} onChange={e => setJson(e.target.value)} rows={12} style={{ width: '100%', fontFamily: 'monospace' }} />
      </Card>
      <div><button className="btn" onClick={save}>Save {layer}</button></div>
      <With perm="moderation.read"><ReportedThemes /></With>
    </div>
  );
}

function ReportedThemes() {
  const { Card } = KIT;
  const r = useApi<{ code: string; name: string; module: string; reports: number; hidden: boolean; owner: string }[]>('/admin/themes?reported=true');
  const act = async (code: string, action: 'hide' | 'unhide') => { await api(`/admin/themes/${code}/${action}`, { method: 'POST' }); r.reload(); };
  return (
    <Card title="Reported shared themes">
      {!r.data ? <p className="muted">{r.error ?? 'Loading…'}</p> : !r.data.length ? <p className="muted">No reports.</p> : (
        <table><thead><tr><th>Code</th><th>Name</th><th>App</th><th>Reports</th><th>Owner</th><th></th></tr></thead><tbody>
          {r.data.map(t => <tr key={t.code}><td>{t.code}</td><td>{t.name}</td><td>{t.module}</td><td>{t.reports}</td><td>{t.owner}</td>
            <td><button className="btn" onClick={() => act(t.code, t.hidden ? 'unhide' : 'hide')}>{t.hidden ? 'Unhide' : 'Hide everywhere'}</button></td></tr>)}
        </tbody></table>)}
      <p className="muted small">Each report is also a Speak Up ticket (target: theme). Hide/unhide is audited.</p>
    </Card>
  );
}
