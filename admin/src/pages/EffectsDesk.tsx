/* Effects desk (owner yes 26 Dec): the effects engine inside the motion system. Everything starts OFF: the main switch, each side, each group.
   A family or a single effect follows its group until set here (the most exact one set wins). Speed, strength, a preset per family,
   which effect plays at a motion place, what advertisers may pick. Per person and per state: the settings layer chosen at the top
   (a state or zone layer), and the person's own switches in People. Saved through PUT /admin/effects (perm config, audited, versioned).
   The full list loads only on this page (GET /admin/effects). Preview tiles use effects.css, the same file the web apps use. */
import { useMemo, useState, type CSSProperties } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { ToolKit } from './ToolKit';
import '../effects.css';

type Fam = { key: string; name: string; group: string; play: string; ms: number; it?: number; heavy: boolean; d3?: boolean; ov?: string; web?: string | null; touch?: boolean; linear?: boolean };
type Fx = { sides?: Record<string, boolean>; groups?: Record<string, boolean>; families?: Record<string, boolean>; items?: Record<string, boolean>; speed?: number; strength?: number;
  presets?: Record<string, string>; places?: Record<string, { fx: string; preset?: string } | null>; ads?: { entrance?: string[]; highlight?: string[] } };
type Desk = { counts: Record<string, number>; presets: string[]; presetAxes: { speed: [string, number][]; strength: [string, number][]; feel: [string, string][] };
  groups: [string, string][]; sides: [string, string][]; named: [string, string, string][]; families: Fam[]; ready: { id: string; group: string; groupName: string; name: string }[];
  adsDefault: { entrance: string[]; highlight: string[] }; layer: string; effects: Fx; live: Fx; features: Record<string, boolean | undefined>; liveFeatures: Record<string, boolean> };

const n0 = (n: number) => n.toLocaleString('en-IN');
const OV: Record<string, number> = { ring: 1, sweep: 1, blob: 1, scan: 1, grain: 1, grid: 1, bar: 1, scrub: 1, halo: 1, tint: 1, dots: 5, confetti: 8 };
const LOOK: CSSProperties = { width: 40, height: 40, borderRadius: 10, background: 'linear-gradient(135deg,#6b4eff,#ff6b4a)', position: 'relative' };

/** One live tile: the family's in-app keyframe (or its drawn layer), at a preset and the desk's speed and strength. */
export function Tile({ f, preset, speed = 1, strength = 1, axes }: { f: Fam; preset: string; speed?: number; strength?: number; axes: Desk['presetAxes'] }) {
  const [s, st, fe] = preset.split('-');
  const k = (axes.strength.find(x => x[0] === st)?.[1] ?? 1) * strength; const ms = Math.round(f.ms * (axes.speed.find(x => x[0] === s)?.[1] ?? 1) / speed);
  const ease = f.linear ? 'linear' : axes.feel.find(x => x[0] === fe)?.[1] ?? 'ease';
  const vars = { '--d': `${ms}ms`, '--e': ease, '--n': 'infinite', '--m': `${(9 * k).toFixed(1)}px`, '--k': k.toFixed(2), '--mn': (9 * k).toFixed(1) } as CSSProperties;
  const moving = f.web ? { animationName: f.web } : {};
  return (
    <div aria-hidden style={{ width: 64, height: 64, display: 'grid', placeItems: 'center', borderRadius: 12, background: 'var(--surface2, #f4f2fb)', overflow: 'hidden', perspective: 600 }}>
      <div className={`lvfx${f.d3 ? ' lvfx-3d' : ''}`} style={{ ...LOOK, ...vars, ...moving }}>
        {f.ov ? <span className={`lvfx-ov lvfx-${f.ov}`} style={{ ...vars, overflow: f.ov === 'ring' || f.ov === 'halo' ? 'visible' : 'hidden' }}>
          {Array.from({ length: OV[f.ov] ?? 1 }, (_, i) => <i key={i} style={{ left: OV[f.ov!] > 1 ? `${10 + i * (80 / OV[f.ov!])}%` : undefined, animationDelay: `${i * 0.18}s` }} />)}</span> : null}
      </div>
    </div>
  );
}

const tri = (v: boolean | undefined) => (v === true ? 'on' : v === false ? 'off' : 'inherit');
const fromTri = (s: string) => (s === 'on' ? true : s === 'off' ? false : null);     // null: back to the group

export const EffectsDesk = () => <><ToolKit /><EffectsBody /></>;
function EffectsBody() {
  const { Card, ApiErr } = KIT;
  const [layer, setLayer] = useState('base');
  const desk = useApi<Desk>(`/admin/effects?layer=${encodeURIComponent(layer)}`);
  const places = useApi<{ places: { key: string; area: string }[] }>('/admin/motion/catalogue');
  const [patch, setPatch] = useState<Fx>({}); const [feat, setFeat] = useState<Record<string, boolean>>({});
  const [openFam, setOpenFam] = useState<string | null>(null); const [q, setQ] = useState(''); const [pk, setPk] = useState(''); const [pfx, setPfx] = useState('fx_007_rise_in'); const [ppre, setPpre] = useState('');
  const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const d = desk.data;
  const cur: Fx = useMemo(() => {
    const e = d?.effects ?? {}; const out: Fx = { ...e };
    for (const [k, v] of Object.entries(patch)) (out as any)[k] = v && typeof v === 'object' && !Array.isArray(v) && k !== 'ads' ? { ...((e as any)[k] ?? {}), ...v } : v;
    return out;
  }, [d, patch]);
  const fams = useMemo(() => Object.fromEntries((d?.families ?? []).map(f => [f.key, f])), [d]);
  if (!d) return desk.error ? <ApiErr msg={desk.error} retry={desk.reload} /> : <Card title="Effects"><p className="muted">Loading…</p></Card>;
  const put = (part: keyof Fx, key: string, v: unknown) => setPatch(p => ({ ...p, [part]: { ...((p as any)[part] ?? {}), [key]: v } }));
  const set = (part: keyof Fx, v: unknown) => setPatch(p => ({ ...p, [part]: v }));
  const famOf = (id: string) => fams[d.named.find(n => n[0] === id)?.[2] ?? id.split('~')[0]];
  const on = (id: string): boolean => { const f = famOf(id); for (const v of [cur.items?.[id], cur.families?.[f?.key ?? ''], cur.groups?.[f?.group ?? '']]) if (typeof v === 'boolean') return v; return false; };
  const feature = (k: string) => feat[k] ?? d.features[k] ?? false;
  const speed = cur.speed ?? 1, strength = cur.strength ?? 1;
  const save = async () => {
    setBusy(true); setMsg(null);
    try { await api(`/admin/effects?layer=${encodeURIComponent(layer)}`, { method: 'PUT', body: { effects: patch, features: feat } }); setPatch({}); setFeat({}); desk.reload(); setMsg(`Saved to ${layer}. The apps use it at their next settings refresh.`); }
    catch (e: any) { setMsg(e?.message ?? String(e)); } finally { setBusy(false); }
  };
  const c = d.counts; const dirty = Object.keys(patch).length + Object.keys(feat).length > 0;
  const choices = [...d.named.map(n => [n[0], `${n[1]} (${n[0].slice(3, 6)})`]), ...d.families.map(f => [f.key, `${f.name} · ${f.group}`])];
  const rgroups = [...new Set(d.ready.map(r => r.group))];
  return (<>
    <Card title={`Effects · ${n0(c.total)} effects`} extra={<button className="btn sm prism" disabled={!dirty || busy} onClick={save}>{busy ? 'Saving…' : 'Save'}</button>}>
      <p className="small">{n0(c.families)} families × {c.presetsEach} presets = {n0(c.presets)} ({c.threeD} 3D families), {c.named} named effects, {c.ready} ready movements for photos and videos. Everything starts OFF.
        A phone set to reduce motion, the person's own less-motion choice and low-end phones always win over these switches. Chat send effects and mood emoji: <a href="#/chatmoods">Chat moods and effects</a>.</p>
      <div className="row small" style={{ gap: 16, flexWrap: 'wrap' }}>
        <label>Settings layer <input value={layer} onChange={e => { setLayer(e.target.value.trim() || 'base'); setPatch({}); setFeat({}); }} aria-label="Settings layer" style={{ width: 160 }} /></label>
        <span className="muted">base = everyone · state:tamil-nadu or zone:… = one state or area</span>
      </div>
      <div className="row" style={{ gap: 20, flexWrap: 'wrap', marginTop: 8 }}>
        {(['effectsEngine', 'adEffects'] as const).map(k => <label key={k}><input type="checkbox" checked={feature(k)} onChange={e => setFeat(f => ({ ...f, [k]: e.target.checked }))} /> <b>{k === 'effectsEngine' ? 'Effects (main switch)' : 'Advertisers pick effects'}</b> <span className="muted small">live now: {d.liveFeatures[k] ? 'on' : 'off'}</span></label>)}
      </div>
      <h4>Sides</h4>
      <div className="row" style={{ gap: 16, flexWrap: 'wrap' }}>{d.sides.map(([k, name]) => <label key={k}><input type="checkbox" checked={cur.sides?.[k] === true} onChange={e => put('sides', k, e.target.checked)} /> {name}</label>)}</div>
      <div className="row" style={{ gap: 24, flexWrap: 'wrap', marginTop: 8 }}>
        <label>Speed {speed.toFixed(1)}× <input type="range" min={0.5} max={2} step={0.1} value={speed} onChange={e => set('speed', +e.target.value)} aria-label="Speed" /></label>
        <label>Strength {strength.toFixed(1)}× <input type="range" min={0.3} max={2} step={0.1} value={strength} onChange={e => set('strength', +e.target.value)} aria-label="Strength" /></label>
      </div>
      {msg ? <p className="small" role="status">{msg}</p> : null}
    </Card>

    <Card title="The 42 named effects">
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill,minmax(150px,1fr))', gap: 10 }}>{d.named.map(([id, name, fam]) => <label key={id} style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
        <Tile f={fams[fam]} preset={cur.presets?.[id] ?? cur.presets?.[fam] ?? 'base-mid-smooth'} speed={speed} strength={strength} axes={d.presetAxes} />
        <span><input type="checkbox" checked={on(id)} onChange={e => put('items', id, e.target.checked)} /> {name}<br /><code className="muted small">{id.slice(3, 6)}{fams[fam].heavy ? ' · heavy' : ''}</code></span></label>)}</div>
    </Card>

    {d.groups.map(([g, gname]) => { const list = d.families.filter(f => f.group === g); return (
      <Card key={g} title={`${gname} · ${list.length} families · ${n0(list.length * c.presetsEach)} presets`} extra={<label className="small"><input type="checkbox" checked={cur.groups?.[g] === true} onChange={e => put('groups', g, e.target.checked)} /> Whole group on</label>}>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill,minmax(230px,1fr))', gap: 10 }}>{list.map(f => <div key={f.key} style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
          <Tile f={f} preset={cur.presets?.[f.key] ?? 'base-mid-smooth'} speed={speed} strength={strength} axes={d.presetAxes} />
          <div className="small"><b>{f.name}</b>{f.heavy ? <span className="muted"> · heavy</span> : null}<br />
            <select value={tri(cur.families?.[f.key])} onChange={e => put('families', f.key, fromTri(e.target.value))} aria-label={`${f.name} switch`}><option value="inherit">as the group</option><option value="on">on</option><option value="off">off</option></select>{' '}
            <select value={cur.presets?.[f.key] ?? ''} onChange={e => put('presets', f.key, e.target.value || null)} aria-label={`${f.name} preset`}><option value="">base-mid-smooth</option>{d.presets.map(p => <option key={p}>{p}</option>)}</select>{' '}
            <button className="btn sm" onClick={() => setOpenFam(openFam === f.key ? null : f.key)}>{openFam === f.key ? 'Close' : '18 presets'}</button></div></div>)}</div>
        {openFam && fams[openFam]?.group === g ? <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill,minmax(170px,1fr))', gap: 8, marginTop: 12 }}>{d.presets.map(p => { const id = `${openFam}~${p}`; return (
          <label key={p} style={{ display: 'flex', gap: 6, alignItems: 'center' }} className="small"><Tile f={fams[openFam]} preset={p} speed={speed} strength={strength} axes={d.presetAxes} /><span><input type="checkbox" checked={on(id)} onChange={e => put('items', id, e.target.checked)} /> {p}</span></label>); })}</div> : null}
      </Card>); })}

    <Card title="Where effects play (motion places)">
      <p className="small muted">An effect plays at a place instead of today's movement, only while the main switch, the place's side and the effect are on. Remove = today's movement.</p>
      <div className="row" style={{ gap: 8, flexWrap: 'wrap' }}>
        <input list="fx-places" placeholder="Motion place, e.g. glow.like" value={pk} onChange={e => setPk(e.target.value)} aria-label="Motion place" style={{ minWidth: 260 }} />
        <datalist id="fx-places">{(places.data?.places ?? []).slice(0, 2000).map(p => <option key={p.key} value={p.key} />)}</datalist>
        <select value={pfx} onChange={e => setPfx(e.target.value)} aria-label="Effect">{choices.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
        <select value={ppre} onChange={e => setPpre(e.target.value)} aria-label="Preset"><option value="">preset of the family</option>{d.presets.map(p => <option key={p}>{p}</option>)}</select>
        <button className="btn sm" disabled={!pk} onClick={() => { put('places', pk.trim(), ppre ? { fx: pfx, preset: ppre } : { fx: pfx }); setPk(''); }}>Set</button>
      </div>
      <table className="small" style={{ marginTop: 8 }}><tbody>{Object.entries({ ...(d.live.places ?? {}), ...(cur.places ?? {}) }).filter(([k]) => !q || k.includes(q)).map(([k, v]) => <tr key={k}>
        <td><code>{k}</code></td><td>{v ? `${famOf(v.fx)?.name ?? v.fx}${v.preset ? ' · ' + v.preset : ''}` : <span className="muted">today's movement</span>}</td>
        <td>{v ? <button className="btn sm" onClick={() => put('places', k, null)}>Remove</button> : null}</td></tr>)}</tbody></table>
      <input placeholder="Filter places" value={q} onChange={e => setQ(e.target.value)} aria-label="Filter places" />
    </Card>

    <Card title="What advertisers may pick (Ads Manager)">
      {(['entrance', 'highlight'] as const).map(part => { const list = cur.ads?.[part] ?? d.adsDefault[part]; return <div key={part}><b className="small">{part === 'entrance' ? 'Entrance' : 'Highlight'}</b>
        <div className="row small" style={{ gap: 12, flexWrap: 'wrap' }}>{d.adsDefault[part].map(id => <label key={id}><input type="checkbox" checked={list.includes(id)} onChange={e => set('ads', { ...(cur.ads ?? d.adsDefault), [part]: e.target.checked ? [...list, id] : list.filter(x => x !== id) })} /> {famOf(id)?.name ?? id}</label>)}</div></div>; })}
      <p className="small muted">An advertiser sees only those that are also on here (Ads Manager side, group, family, effect).</p>
    </Card>

    <Card title={`Ready movements for photos and videos · ${d.ready.length}`}>
      <p className="small muted">They stay under the Studio's own switch. Untick one to take it out of the Studio list.</p>
      {rgroups.map(g => { const rs = d.ready.filter(r => r.group === g); return <details key={g}><summary className="small">{rs[0].groupName} · {rs.length}
        <label style={{ marginLeft: 12 }}><input type="checkbox" checked={cur.families?.[g] !== false} onChange={e => put('families', g, e.target.checked ? null : false)} /> group</label></summary>
        <div className="row small" style={{ gap: 12, flexWrap: 'wrap' }}>{rs.map(r => <label key={r.id}><input type="checkbox" checked={cur.items?.[r.id] !== false && cur.families?.[g] !== false} onChange={e => put('items', r.id, e.target.checked ? null : false)} /> {r.name}</label>)}</div></details>; })}
    </Card>
  </>);
}
