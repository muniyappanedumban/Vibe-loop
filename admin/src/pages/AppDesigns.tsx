/* The look builder of the design centre (step 62, 26 Dec). It left the panel on 12 Dec when one design was enough; the owner's new design centre asks for it again.
   Every app design in one place (owner, 3 Dec 2026): today's look, the six earlier designs and the eleven new ones. For the layer open above (everyone, a country,
   a state or zone, a slab): on or off, which one people start with, whether they may choose, and changes to a design's colours, corners, text and parts.
   Saved, audited and rolled back with the layer. The server refuses colours whose text can't be read. */
import { useEffect, useState } from 'react';
import { api } from '../api';
import { KIT } from '../App';

type J = Record<string, any>;
type LE = { draft: J; inherited: J; isLang: boolean; layer: string; upd: (f: (d: J) => void) => void };
export const SIX = [['stage', '1 Stage'], ['tiles', '2 Tiles'], ['aura', '3 Aura'], ['saffron', '4 Saffron'], ['clean', '5 Clean light'], ['midnight', '6 Midnight']] as const;
export const ELEVEN = [['still', 'Still'], ['frontrow', 'Front Row'], ['monsoon', 'Monsoon Glass'], ['orbit', 'Orbit'], ['sunday', 'The Sunday Loop'], ['sticker', 'Sticker Book'], ['raga', 'Night Raga'], ['intheloop', 'In the Loop'], ['yours', 'Yours Truly'], ['boardroom', 'Boardroom'], ['atrium', 'Atrium']] as const;
const ALL: readonly (readonly [string, string])[] = [...ELEVEN, ...SIX];
const PARTS = [['bar', 'Tab bar'], ['feed', 'Glow home'], ['profile', 'Profile'], ['chats', 'Chat list']] as const;
const COLOURS = [['primary', 'Main'], ['secondary', 'Second'], ['accent', 'Accent'], ['bg', 'Page'], ['surface', 'Cards'], ['ink', 'Text'], ['border', 'Lines']] as const;
const DARK = [['primary', 'Main'], ['bg', 'Page'], ['surface', 'Cards'], ['ink', 'Text'], ['border', 'Lines']] as const;
const HEX = /^#[0-9a-f]{6}$/i;
/** Puts a value in a nested object, or takes it out (and the empty boxes around it) when it is undefined. */
export function put(o: J, path: string[], v: unknown): J {
  const [k, ...rest] = path; const n = { ...o };
  const x = rest.length ? put(n[k] ?? {}, rest, v) : v;
  if (x === undefined || (rest.length && !Object.keys(x as J).length)) delete n[k]; else n[k] = x;
  return n;
}

/** The designs this page has names for, and any the server has that it doesn't know yet: a new look shows up by itself. */
export const newer = (looks: J | null): [string, string][] => Object.keys(looks ?? {}).filter(k => !ALL.some(([n]) => n === k)).map(k => [k, k.replace(/([a-z0-9])([A-Z])/g, '$1 $2').replace(/^./, c => c.toUpperCase())]);

export function LookBuilder() {
  const { Gate, LayerBar, useLayerEditor } = KIT; const e = useLayerEditor();
  return <Gate rs={e.rs}>{() => <><LayerBar e={e} note="A look is saved, checked by a second person when that is on, and can be taken back like every setting." /><AppDesigns e={e as unknown as LE} /></>}</Gate>;
}

function AppDesigns({ e }: { e: LE }) {
  const { Card, Pill, cfgMerge } = KIT; const dis = e.isLang; const [looks, setLooks] = useState<J | null>(null); const [no, setNo] = useState<string | null>(null); const [open, setOpen] = useState<string | null>(null); const [dark, setDark] = useState(false); const [mod, setMod] = useState<'social' | 'chat'>('social');
  useEffect(() => { api<J>('/admin/designs/looks').then(setLooks).catch(x => setNo((x as Error).message)); }, []);
  const eff: J = cfgMerge({ default: 'current', userChoice: true }, cfgMerge(e.inherited.designs ?? {}, e.draft.designs ?? {}));
  const set = (path: string[], v: unknown) => e.upd(d => { const n = put(d.designs ?? {}, path, v); if (Object.keys(n).length) d.designs = n; else delete d.designs; });
  const fresh = newer(looks), all = [...fresh, ...ALL]; const on = all.filter(([k]) => eff[k] === true); const label = (k: string) => all.find(([n]) => n === k)?.[1] ?? k;
  const sent = (e.draft.appearance?.skyline?.legacyDesigns ?? e.inherited.appearance?.skyline?.legacyDesigns ?? false) === true;
  const flip = (k: string, v: boolean) => { set([k], v); if (!v && eff.default === k) set(['default'], 'current'); };
  const box = ([k, l]: readonly [string, string]) => { const t = look(looks, eff, k, mod, dark); const is = eff[k] === true;
    return <div key={k} data-design={k} style={{ border: `2px solid ${is ? 'var(--brand, #5b4cf5)' : 'var(--line, #d8dce6)'}`, borderRadius: 14, overflow: 'hidden', display: 'flex', flexDirection: 'column' }}>
      {t && <Preview t={t} mod={mod} shot={ELEVEN.some(([n]) => n === k) ? `designs/${k}-${mod === 'social' ? 'glow' : 'hush'}-${dark ? 'dark' : 'light'}.jpg` : null} name={l} />}
      <div style={{ padding: 10, display: 'grid', gap: 8 }}>
        <label className="row"><input type="checkbox" checked={is} disabled={dis} onChange={x => flip(k, x.target.checked)} /> <b>{l}</b>{eff.default === k && is && <Pill tone="mint">start</Pill>}{eff.edit?.[k] && <Pill tone="amber">changed</Pill>}</label>
        <button type="button" className="btn sm ghost" disabled={dis || !looks} aria-expanded={open === k} onClick={() => setOpen(open === k ? null : k)}>{open === k ? 'Close' : 'Modify'}</button>
      </div></div>; };
  return <Card title="App designs" extra={e.draft.designs ? <Pill tone="violet">set in this layer</Pill> : <Pill tone="gray">inherited</Pill>}>
    <p className="note">These settings are for <b>{e.layer === 'base' ? 'everyone' : e.layer}</b>. Open another layer above to give a country, a state or a group its own designs. Today's look is always there.</p>
    <label className="row"><input type="checkbox" checked={sent} disabled={dis} onChange={x => e.upd(d => { const n = put(d.appearance ?? {}, ['skyline', 'legacyDesigns'], x.target.checked); d.appearance = n; })} /> <b>Send these looks to phones</b></label>
    <p className="small muted">While this is off, everybody has the one LoopVib design and nothing below reaches a phone.</p>
    {no && <p role="alert" className="small">The designs could not load: {no}</p>}
    <div className="row" style={{ gap: 16, flexWrap: 'wrap' }}>
      <label className="row">People start with <select value={on.some(([k]) => k === eff.default) ? eff.default : 'current'} disabled={dis} onChange={x => set(['default'], x.target.value)}><option value="current">Today's look</option>{on.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>
      <label className="row"><input type="checkbox" checked={!!eff.userChoice} disabled={dis || !on.length} onChange={x => set(['userChoice'], x.target.checked)} /> People may choose another one</label>
      <button type="button" className="btn sm ghost" disabled={dis} onClick={() => ELEVEN.forEach(([k]) => flip(k, true))}>Turn on all eleven</button>
      <button type="button" className="btn sm ghost" disabled={dis} onClick={() => ELEVEN.forEach(([k]) => flip(k, false))}>Turn off all eleven</button>
      {e.draft.designs && <button type="button" className="linkbtn small" onClick={() => e.upd(d => { delete d.designs; })}>Use what is inherited</button>}</div>
    <div className="row" style={{ gap: 12, marginTop: 12 }}><label className="row"><input type="checkbox" checked={dark} onChange={x => setDark(x.target.checked)} /> Dark</label>
      <select aria-label="Which side of the app" value={mod} onChange={x => setMod(x.target.value as 'social' | 'chat')}><option value="social">Glow</option><option value="chat">Hush</option></select></div>
    {open && looks && <Edit k={open} name={label(open)} looks={looks} eff={eff} own={e.draft.designs?.edit?.[open] ?? {}} mod={mod} dark={dark} dis={dis} set={(p, v) => set(['edit', open, ...p], v)} reset={() => set(['edit', open], undefined)} />}
    {fresh.length > 0 && <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill,minmax(170px,1fr))', gap: 12, marginTop: 12 }}>{fresh.map(box)}</div>}
    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill,minmax(170px,1fr))', gap: 12, marginTop: 12 }}>{ELEVEN.map(box)}</div>
    <h4 style={{ marginTop: 20 }}>Earlier designs</h4>
    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill,minmax(170px,1fr))', gap: 12 }}>{SIX.map(box)}</div>
  </Card>;
}
/** A design's colours with the changes made here, in light or dark. */
export function look(looks: J | null, eff: J, k: string, mod: 'social' | 'chat', dark: boolean): J | null {
  const t = looks?.[k]?.[mod]; if (!t) return null; const c = eff.edit?.[k]?.[mod] ?? {};
  const all = { ...t, ...c, dark: { ...t.dark, ...c.dark }, type: { ...t.type, ...c.type } };
  return dark ? { ...all, ...all.dark } : all;
}
function Preview({ t, mod, shot, name }: { t: J; mod: 'social' | 'chat'; shot: string | null; name: string }) {
  const [bad, setBad] = useState<string | null>(null); const r = t.radius === 'sharp' ? 3 : t.radius === 'soft' ? 12 : 20;
  if (shot && bad !== shot) return <img src={shot} alt={`${name}, a real screen`} loading="lazy" onError={() => setBad(shot)} style={{ width: '100%', aspectRatio: '390 / 700', objectFit: 'cover', objectPosition: 'top', display: 'block' }} />;
  return <div aria-label={`${name} colours`} style={{ background: t.bg, color: t.ink, padding: 12, minHeight: 170, display: 'grid', gap: 8, alignContent: 'start' }}>
    <div style={{ fontWeight: t.type?.headingWeight ?? 700, fontSize: 16 * (t.type?.scale ?? 1) }}>{name}</div>
    <div style={{ background: t.surface, border: `1px solid ${t.border}`, borderRadius: r, padding: 10, fontSize: 13 }}>{mod === 'chat' ? 'A message' : 'A Drop'}</div>
    <div style={{ background: t.primary, color: '#fff', borderRadius: r, padding: '8px 10px', fontSize: 13, fontWeight: 700, textAlign: 'center' }}>{mod === 'chat' ? 'Send' : 'Follow'}</div></div>;
}
function Edit({ k, name, looks, eff, own, mod, dark, dis, set, reset }: { k: string; name: string; looks: J; eff: J; own: J; mod: 'social' | 'chat'; dark: boolean; dis: boolean; set: (p: string[], v: unknown) => void; reset: () => void }) {
  const t = look(looks, eff, k, mod, dark)!; const at = dark ? [mod, 'dark'] : [mod]; const parts = eff.edit?.[k]?.parts ?? {}; const eleven = ELEVEN.some(([n]) => n === k);
  return <section aria-label={`Modify ${name}`} data-testid="design-edit" style={{ border: '1px solid var(--line, #d8dce6)', borderRadius: 14, padding: 16, marginTop: 12, display: 'grid', gap: 14 }}>
    <div className="row" style={{ justifyContent: 'space-between' }}><b>{name}: {mod === 'social' ? 'Glow' : 'Hush'}, {dark ? 'dark' : 'light'}</b><button type="button" className="btn sm ghost" disabled={dis || !Object.keys(own).length} onClick={reset}>Undo changes in this layer</button></div>
    <div className="row" style={{ gap: 14, flexWrap: 'wrap' }}>{(dark ? DARK : COLOURS).map(([c, l]) => <label key={c} style={{ display: 'grid', gap: 4 }}><span className="small">{l}</span>
      <input type="color" disabled={dis} value={HEX.test(t[c] ?? '') ? t[c].toLowerCase() : '#000000'} onChange={x => set([...at, c], x.target.value.toUpperCase())} /></label>)}</div>
    {!dark && <div className="row" style={{ gap: 14, flexWrap: 'wrap' }}>
      <label className="row">Corners <select value={t.radius} disabled={dis} onChange={x => set([mod, 'radius'], x.target.value)}><option value="sharp">Square</option><option value="soft">Soft</option><option value="round">Round</option></select></label>
      <label className="row">Headings <select value={String(t.type?.headingWeight ?? 700)} disabled={dis} onChange={x => set([mod, 'type', 'headingWeight'], Number(x.target.value))}>{[500, 600, 700, 800, 900].map(w => <option key={w} value={w}>{w === 500 ? 'Light' : w === 600 ? 'Medium' : w === 700 ? 'Bold' : w === 800 ? 'Heavy' : 'Black'}</option>)}</select></label>
      <label className="row">Text size <select value={String(t.type?.scale ?? 1)} disabled={dis} onChange={x => set([mod, 'type', 'scale'], Number(x.target.value))}>{[...new Set([0.95, 1, 1.02, 1.04, 1.06, 1.1, t.type?.scale ?? 1])].sort().map(s => <option key={s} value={s}>{Math.round(s * 100)}%</option>)}</select></label></div>}
    {eleven && <div className="row" style={{ gap: 14, flexWrap: 'wrap' }}>{PARTS.map(([p, l]) => <label key={p} className="row">{l} from <select value={parts[p] ?? k} disabled={dis} onChange={x => set(['parts', p], x.target.value)}>{ELEVEN.map(([n, nl]) => <option key={n} value={n}>{n === k ? `${nl} (its own)` : nl}</option>)}</select></label>)}</div>}
    <p className="small">Saving is refused if any text would be hard to read. People see the change the next time the app opens.</p>
  </section>;
}
