/* APPEAR-2 Appearance control: which light/dark/system modes Glow and Hush offer, whether they may differ,
   defaults, Hush chat wallpapers (kinds + curated presets) and the keyboard-look option — per config layer.
   Reads GET /admin/config/layers, writes PUT /admin/config/{layer} with the layer's other keys kept.
   R190 Admin · Appearance: the Skyline design (features.skyline; one person or a group through Access grants), its glass mode,
   keeping or retiring the older designs for Skyline people, and the master motion switch. The server enforces all of it
   (appearance_cfg.for_person): without Skyline nobody is sent glass. The phone's reduce-motion is always respected. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { With } from './SmallCards';
import { API_URL, api, useApi } from '../api';
import { LABELS as L, SKY, previewGround, type SkyMod, type SkyMode } from '../skylineAdmin';
import { codeWord } from '../plainWords';
import { DesignCentre } from './DesignCentre';
import { LookBuilder } from './AppDesigns';

type Mode = 'light' | 'dark' | 'system' | 'schedule' | 'glass';
type Preset = { id: string; name: string; kind: string; color?: string; colors?: string[]; image?: string; tint?: string; tintOpacity?: number };
type Ap = { modes?: Partial<Record<'social' | 'chat', Mode[]>>; split?: boolean; defaults?: Partial<Record<'social' | 'chat', Mode>>;
  wallpapers?: { enabled?: boolean; home?: boolean; kinds?: Record<string, boolean>; presets?: Preset[] }; keyboard?: { enabled?: boolean };
  amoled?: { enabled?: boolean }; schedule?: { from?: string; to?: string };
  colorStudio?: { enabled?: boolean }; sharedThemes?: { enabled?: boolean; maxPublished?: number }; skyline?: { legacyDesigns?: boolean } };
const MODES: Mode[] = ['light', 'dark', 'system', 'schedule', 'glass'];
const KINDS = ['plain', 'color', 'gradient', 'photo', 'personal', 'dark', 'filter'];
const MOD = { social: 'Glow', chat: 'Hush' } as const;

/** The ready wallpapers as a list with a small picture of each: add a colour, two colours or a photo, rename, take out. The text below stays for developers. */
function Wallpapers({ json, setJson }: { json: string; setJson: (t: string) => void }) {
  const [kind, setKind] = useState<'color' | 'gradient' | 'photo'>('color'), [name, setName] = useState(''), [a, setA] = useState('#5b4cf5'), [b, setB] = useState('#e0569b'), [image, setImage] = useState('');
  let list: Preset[]; try { const v: unknown = JSON.parse(json || '[]'); if (!Array.isArray(v)) throw new Error('not a list'); list = v as Preset[]; } catch { return <p className="red small" role="alert">The text below cannot be read as a list of wallpapers. Correct it, or close the page without saving.</p>; }
  const put = (l: Preset[]) => setJson(JSON.stringify(l, null, 1)), photoOk = image.trim().startsWith('/media/');
  const look = (p: Preset) => p.image ? { backgroundImage: `url("${encodeURI(p.image.startsWith('/') ? API_URL + p.image : p.image)}")`, backgroundSize: 'cover' } : p.colors?.length ? { background: `linear-gradient(160deg, ${p.colors.join(', ')})` } : { background: p.color ?? 'var(--surface)' };
  const add = () => { const n = name.trim(), base = n.toLowerCase().replace(/[^a-z0-9]+/g, '-').slice(0, 16).replace(/^-|-$/g, '') || 'wallpaper'; let id = base; for (let i = 2; list.some(p => p.id === id); i++) id = `${base}-${i}`;
    put([...list, kind === 'color' ? { id, name: n, kind, color: a } : kind === 'gradient' ? { id, name: n, kind, colors: [a, b] } : { id, name: n, kind, image: image.trim() }]); setName(''); setImage(''); };
  return <div>
    <p className="muted small">Ready wallpapers people can choose from: {list.length} of at most 40.</p>
    <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>{list.map((p, i) => <div key={p.id} style={{ width: 118 }}><div aria-hidden="true" style={{ height: 74, borderRadius: 12, border: '1px solid var(--line)', ...look(p) }} />
      <input aria-label={`Name of wallpaper ${i + 1}`} value={p.name} maxLength={24} style={{ width: '100%', marginTop: 4 }} onChange={e => put(list.map((x, j) => j === i ? { ...x, name: e.target.value } : x))} />
      <div className="row small" style={{ justifyContent: 'space-between' }}><span className="muted">{codeWord(p.kind)}</span><button className="btn sm ghost" aria-label={`Take out ${p.name}`} onClick={() => put(list.filter((_, j) => j !== i))}>Take out</button></div></div>)}</div>
    <div className="row wrap mt" style={{ gap: 8 }}><select aria-label="Kind of wallpaper" value={kind} onChange={e => setKind(e.target.value as typeof kind)}><option value="color">One colour</option><option value="gradient">Two colours</option><option value="photo">A photo</option></select>
      <input aria-label="Name of the new wallpaper" placeholder="Name" maxLength={24} value={name} onChange={e => setName(e.target.value)} />
      {kind === 'photo' ? <input aria-label="Photo address" placeholder="/media/… (upload it in Media first)" value={image} onChange={e => setImage(e.target.value)} /> : <><input type="color" aria-label="Colour" value={a} onChange={e => setA(e.target.value)} />{kind === 'gradient' ? <input type="color" aria-label="Second colour" value={b} onChange={e => setB(e.target.value)} /> : null}</>}
      <button className="btn sm" disabled={list.length >= 40 || name.trim().length < 2 || (kind === 'photo' && !photoOk)} onClick={add}>Add wallpaper</button></div></div>;
}

const building = () => new URLSearchParams(location.hash.split('?')[1] ?? '').get('part') === 'look';
export function AppearancePage() {
  const [build, setBuild] = useState(building);
  useEffect(() => { const f = () => setBuild(building()); addEventListener('hashchange', f); return () => removeEventListener('hashchange', f); }, []);
  return build ? <><p><a className="link" href="#/appearance">Back to Appearance</a></p><LookBuilder /></> : <AppearanceHome />;
}

function AppearanceHome() {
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
      <Card title="Appearance: who it is for">
        <select aria-label="Who it is for" value={layer} onChange={e => setLayer(e.target.value)}>{Object.keys(layers.data.layers).filter(k => !k.startsWith('lang:')).map(k => <option key={k} value={k}>{codeWord(k)}</option>)}</select>
        <p className="muted small">India, a zone or a creator tier can have its own look in place of everyone's. A language can't change appearance.</p>
        {msg ? <p className="small">{msg}</p> : null}
      </Card>
      <DesignCentre layer={layer} now={layers.data.layers[layer] ?? {}} reload={() => { layers.reload(); eff.reload(); }} />
      <Card title={`${L.design} design`}>
        <label><input type="checkbox" checked={sky === true} onChange={e => setSky(e.target.checked)} /> {L.design} for everyone in the group chosen above</label>
        <p className="muted small">Off by default. For one person or a group first, use Access grants (feature "skyline"); place rules and rollout work as for any switch.</p>
        <p className="muted small">The {L.glass.toLowerCase()} mode below is sent only to people who have {L.design}. Previews below use the real {L.design} colours; a dimmed one is a mode people can't pick.</p>
        <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', marginTop: 8 }}>
          {(['glow', 'hush'] as const).flatMap(m => (['light', 'dark', 'glass'] as const).map(md => <SkyPreview key={m + md} mod={m} mode={md} off={!(val('modes')?.[m === 'glow' ? 'social' : 'chat'] ?? MODES).includes(md)} />))}
        </div>
      </Card>
      <Card title="Motion">
        <label><input type="checkbox" checked={motion !== false} onChange={e => setMotion(e.target.checked)} /> Animations on (off: nothing moves any more, games included)</label><br />
        <label><input type="checkbox" checked disabled /> Respect the phone's reduce-motion setting</label>
        <p className="muted small">Always on: a person's accessibility setting can't be overridden from here. Areas and single places are in Motion &amp; graphics.</p>
      </Card>
      <Card title="Light / dark / system / glass">
        {(['social', 'chat'] as const).map(mod => (
          <div key={mod} style={{ marginBottom: 10 }}>
            <b>{MOD[mod]}</b>{' '}
            {MODES.map(m => <label key={m} style={{ marginRight: 12 }}><input type="checkbox" checked={(val('modes')?.[mod] ?? MODES).includes(m)} onChange={() => toggleMode(mod, m)} /> {codeWord(m)}</label>)}
            {' '}default:{' '}
            <select aria-label="Default look" value={val('defaults')?.[mod] ?? (mod === 'chat' ? 'system' : 'light')} onChange={e => setAp({ ...ap, defaults: { ...(val('defaults') ?? {}), [mod]: e.target.value as Mode } })}>
              {(val('modes')?.[mod] ?? MODES).map(m => <option key={m} value={m}>{codeWord(m)}</option>)}</select>
          </div>))}
        <label><input type="checkbox" checked={val('split') === true} onChange={e => setAp({ ...ap, split: e.target.checked })} /> Let people use different looks for Glow and Hush (e.g. Glow light, Hush dark)</label><br />
        <label><input type="checkbox" checked={val('amoled')?.enabled !== false} onChange={e => setAp({ ...ap, amoled: { enabled: e.target.checked } })} /> Offer pure-black (AMOLED) dark</label><br />
        <span className="small">Night schedule (mode "schedule", phone time): dark from <input type="time" aria-label="Dark from" value={val('schedule')?.from ?? '19:00'} onChange={e => setAp({ ...ap, schedule: { ...(val('schedule') ?? {}), from: e.target.value } })} />
          {' '}to <input type="time" aria-label="Dark to" value={val('schedule')?.to ?? '07:00'} onChange={e => setAp({ ...ap, schedule: { ...(val('schedule') ?? {}), to: e.target.value } })} /></span><br />
        <label><input type="checkbox" checked={!!val('colorStudio')?.enabled} onChange={e => setAp({ ...ap, colorStudio: { enabled: e.target.checked } })} /> Personal colour studio (people pick their own Glow/Hush colours; the text always stays readable)</label><br />
        <label><input type="checkbox" checked={!!val('sharedThemes')?.enabled} onChange={e => setAp({ ...ap, sharedThemes: { ...(val('sharedThemes') ?? {}), enabled: e.target.checked } })} /> Shareable themes (share/import by code; reports go to Speak Up)</label>{' '}
        max per person <input type="number" min={0} max={100} aria-label="Most shared themes per person" value={val('sharedThemes')?.maxPublished ?? 10} style={{ width: 60 }} onChange={e => setAp({ ...ap, sharedThemes: { ...(val('sharedThemes') ?? {}), maxPublished: Number(e.target.value) } })} /><br />
        <label><input type="checkbox" checked={val('keyboard')?.enabled === true} onChange={e => setAp({ ...ap, keyboard: { enabled: e.target.checked } })} /> Offer a keyboard look choice (iOS; Android follows the phone)</label>
      </Card>
      <Card title="Hush chat wallpapers">
        <label><input type="checkbox" checked={w.enabled !== false} onChange={e => setAp({ ...ap, wallpapers: { ...(ap.wallpapers ?? {}), enabled: e.target.checked } })} /> Wallpapers on</label>{' '}
        <label><input type="checkbox" checked={w.home === true} onChange={e => setAp({ ...ap, wallpapers: { ...(ap.wallpapers ?? {}), home: e.target.checked } })} /> People may also pick a background for Glow home</label>
        <div style={{ margin: '8px 0' }}>{KINDS.map(k => <label key={k} style={{ marginRight: 12 }}><input type="checkbox" checked={w.kinds?.[k] !== false}
          onChange={e => setAp({ ...ap, wallpapers: { ...(ap.wallpapers ?? {}), kinds: { ...(w.kinds ?? {}), [k]: e.target.checked } } })} /> {codeWord(k)}</label>)}</div>
        <Wallpapers json={json} setJson={setJson} />
        <details className="mt"><summary className="small">As text, for developers</summary><textarea aria-label="Wallpapers as text" value={json} onChange={e => setJson(e.target.value)} rows={12} style={{ width: '100%', fontFamily: 'monospace' }} /></details>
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
          {r.data.map(t => <tr key={t.code}><td>{t.code}</td><td>{t.name}</td><td>{codeWord(t.module)}</td><td>{t.reports}</td><td>{t.owner}</td>
            <td><button className="btn" onClick={() => act(t.code, t.hidden ? 'unhide' : 'hide')}>{t.hidden ? 'Unhide' : 'Hide everywhere'}</button></td></tr>)}
        </tbody></table>)}
      <p className="muted small">Each report is also a Speak Up ticket (target: theme). Hide/unhide is kept in the history.</p>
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
