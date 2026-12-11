/* APPEAR-2 Appearance control: which light/dark/system modes Glow and Hush offer, whether they may differ,
   defaults, Hush chat wallpapers (kinds + curated presets) and the keyboard-look option — per config layer.
   Reads GET /admin/config/layers, writes PUT /admin/config/{layer} with the layer's other keys kept.
   R190 Admin · Appearance: the Skyline design (features.skyline; one person or a group through Access grants), its glass mode,
   keeping or retiring the older designs for Skyline people, and the master motion switch. The server enforces all of it
   (appearance_cfg.for_person): without Skyline nobody is sent glass. The phone's reduce-motion is always respected. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { With } from './SmallCards';
import { api, useApi } from '../api';
import { LABELS as L, SKY, previewGround, themeStudioRetired, type SkyMod, type SkyMode } from '../skylineAdmin';

type Mode = 'light' | 'dark' | 'system' | 'schedule' | 'glass';
type Preset = { id: string; name: string; kind: string; color?: string; colors?: string[]; image?: string; tint?: string; tintOpacity?: number };
type Ap = { modes?: Partial<Record<'social' | 'chat', Mode[]>>; split?: boolean; defaults?: Partial<Record<'social' | 'chat', Mode>>;
  wallpapers?: { enabled?: boolean; kinds?: Record<string, boolean>; presets?: Preset[] }; keyboard?: { enabled?: boolean };
  amoled?: { enabled?: boolean }; schedule?: { from?: string; to?: string };
  colorStudio?: { enabled?: boolean }; sharedThemes?: { enabled?: boolean; maxPublished?: number }; skyline?: { legacyDesigns?: boolean } };
const MODES: Mode[] = ['light', 'dark', 'system', 'schedule', 'glass'];
const KINDS = ['plain', 'color', 'gradient', 'photo', 'personal', 'dark', 'filter'];
const MOD = { social: 'Glow', chat: 'Hush' } as const;

export function AppearancePage() {
  const { Card } = KIT;
  const layers = useApi<{ layers: Record<string, any> }>('/admin/config/layers');
  const eff = useApi<{ appearance: Ap }>('/admin/config/preview');
  const [layer, setLayer] = useState('base');
  const [ap, setAp] = useState<Ap>({}); const [json, setJson] = useState(''); const [msg, setMsg] = useState<string | null>(null);
  const [sky, setSky] = useState<boolean | undefined>(); const [motion, setMotion] = useState<boolean | undefined>();
  useEffect(() => { const L = layers.data?.layers?.[layer] ?? {}; const a = L.appearance ?? {}; setAp(a); setSky(L.features?.skyline); setMotion(L.motion?.master); setJson(JSON.stringify(a.wallpapers?.presets ?? eff.data?.appearance?.wallpapers?.presets ?? [], null, 2)); }, [layers.data, layer, eff.data]);
  const base = eff.data?.appearance ?? {};
  const val = <K extends keyof Ap>(k: K): Ap[K] => (ap[k] ?? (base as any)[k]);
  const save = async () => {
    try {
      let presets: Preset[] | undefined; try { presets = JSON.parse(json); } catch { setMsg('Presets must be valid JSON'); return; }
      const next = { ...ap, wallpapers: { ...(ap.wallpapers ?? {}), presets } };
      const L = layers.data?.layers?.[layer] ?? {};
      const features = sky === undefined ? L.features : { ...(L.features ?? {}), skyline: sky };
      const mo = motion === undefined ? L.motion : { ...(L.motion ?? {}), master: motion };
      await api(`/admin/config/${encodeURIComponent(layer)}`, { method: 'PUT', body: { ...L, appearance: next, ...(features ? { features } : {}), ...(mo ? { motion: mo } : {}) } });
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
      <Card title={`${L.design} design`}>
        <label><input type="checkbox" checked={sky === true} onChange={e => setSky(e.target.checked)} /> {L.design} for everyone this layer covers</label>
        <p className="muted small">Off by default. For one person or a group first, use Access grants (feature "skyline"); place rules and rollout work as for any switch.</p>
        <label><input type="checkbox" checked={val('skyline')?.legacyDesigns !== false} onChange={e => setAp({ ...ap, skyline: { legacyDesigns: e.target.checked } })} /> Keep the older designs for people who have {L.design}</label>
        <p className="muted small">Leave on until {L.design} is checked on phones. The {L.glass.toLowerCase()} mode below is sent only to people who have {L.design}. Previews below use the real {L.design} colours; a dimmed one is a mode people can't pick.</p>
        <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', marginTop: 8 }}>
          {(['glow', 'hush'] as const).flatMap(m => (['light', 'dark', 'glass'] as const).map(md => <SkyPreview key={m + md} mod={m} mode={md} off={!(val('modes')?.[m === 'glow' ? 'social' : 'chat'] ?? MODES).includes(md)} />))}
        </div>
        <p className="muted small">{themeStudioRetired(layers.data.layers.base) ? `${L.studio} is retired: ${L.design} is on for everyone and the older designs are off.` : `${L.studio} stays until ${L.design} is on for everyone in base and "keep the older designs" is off; then this page is the only theme manager.`}</p>
      </Card>
      <Card title="Motion">
        <label><input type="checkbox" checked={motion !== false} onChange={e => setMotion(e.target.checked)} /> Animations on (master switch: off stops every motion, games included)</label><br />
        <label><input type="checkbox" checked disabled /> Respect the phone's reduce-motion setting</label>
        <p className="muted small">Always on: a person's accessibility setting can't be overridden from here. Areas and single places are in Motion &amp; graphics.</p>
      </Card>
      <Card title="Light / dark / system / glass">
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

/** A live preview with the real Skyline tokens: a card, a line of text, a button and a link, in one module and mode. */
function SkyPreview({ mod, mode, off }: { mod: SkyMod; mode: SkyMode; off: boolean }) {
  const t = SKY[mod][mode];
  return (
    <div title={`${L[mod]} · ${L[mode]}${off ? ' (off: people can\'t pick it)' : ''}`} style={{ opacity: off ? 0.45 : 1, width: 168, borderRadius: 14, padding: 10, background: previewGround(mod, mode), border: '1px solid var(--line)' }}>
      <div style={{ background: t.surface, border: `1px solid ${t.line}`, borderRadius: 12, padding: 10, backdropFilter: mode === 'glass' ? 'blur(20px)' : undefined }}>
        <div style={{ color: t.ink, fontWeight: 800, fontSize: 13 }}>{L[mod]} · {L[mode]}{off ? ' · off' : ''}</div>
        <div style={{ color: t.inkSoft, fontSize: 11, margin: '4px 0 8px' }}>{mod === 'hush' ? 'Ananya sent you a message' : 'Ananya posted a new Glow'}</div>
        <div style={{ borderRadius: 999, padding: '5px 0', textAlign: 'center', fontSize: 11, fontWeight: 700, color: mode === 'light' ? '#FFFFFF' : SKY[mod].dark.bg, background: `linear-gradient(135deg, ${t.grad[0]}, ${t.grad[1]})` }}>Follow</div>
        <div style={{ color: t.accent, fontSize: 11, marginTop: 6, fontWeight: 600 }}>See profile</div>
      </div>
    </div>
  );
}
