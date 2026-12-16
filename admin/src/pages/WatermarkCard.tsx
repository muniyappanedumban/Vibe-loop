/* The watermark on saved photos and videos (owner 16 Dec): on or off, name, design, date or time, place, days, and each creator's own choice, for
   everyone or one zone or plan. Saved in the config layer as `watermark`; backend/app/watermark.py checks and draws it. */
import type React from 'react';
import { KIT } from '../App';

import { MARK, markProblem, markParts, type Mark } from '../watermark';
const PLACES: [string, string][] = [['top_left', 'Top left'], ['top_right', 'Top right'], ['bottom_left', 'Bottom left'], ['bottom_right', 'Bottom right'], ['center', 'Middle']];
const DESIGNS: [string, string][] = [['pill', 'Dark label'], ['light', 'White label'], ['brand', 'Blue and violet label'], ['outline', 'Outlined label'], ['plain', 'Words only'], ['stamp', 'Stamp']];
const DATES: [string, string][] = [['off', 'Not shown'], ['date', 'Posting date'], ['time', 'Posting date and time']];
const WHERE: [string, string][] = [['off', 'Not shown'], ['admin', 'A place you write here'], ['poster', 'The place on the post, if its creator agrees']];
const FLEX: Record<string, [string, string]> = { top_left: ['flex-start', 'flex-start'], top_right: ['flex-start', 'flex-end'], bottom_left: ['flex-end', 'flex-start'], bottom_right: ['flex-end', 'flex-end'], center: ['center', 'center'] };
const LOOK: Record<string, (o: number) => React.CSSProperties> = {
  pill: o => ({ background: `rgba(0,0,0,${0.7 * o})`, color: '#fff' }), light: o => ({ background: `rgba(255,255,255,${0.9 * o})`, color: '#0E1C44' }), brand: () => ({ background: 'linear-gradient(90deg,#2F6BFF,#7C5CFF)', color: '#fff' }),
  outline: o => ({ background: `rgba(0,0,0,${0.47 * o})`, color: '#fff', border: '1px solid #fff' }), plain: () => ({ color: '#fff', textShadow: '0 0 4px #000' }), stamp: o => ({ background: `rgba(0,0,0,${0.55 * o})`, color: '#fff', border: '4px double #fff', borderRadius: 10 }) };

export function WatermarkCard() {
  const { useLayerEditor, LayerBar, Gate, Card, Toggle } = KIT; const e = useLayerEditor();
  return <Gate rs={e.rs}>{() => {
    const m: Mark = { ...MARK, ...(e.inherited.watermark ?? {}), ...(e.draft.watermark ?? {}) }; const on = m.enabled && m.brand; const no = e.isLang || !on;
    const set = (v: Partial<Mark>) => e.upd(d => { d.watermark = { ...(d.watermark ?? {}), ...v }; }); const [v, h] = FLEX[m.position] ?? FLEX.bottom_right; const bad = markProblem(m);
    const pick = (label: string, k: 'position' | 'design' | 'date' | 'place', of: [string, string][]) => <tr><td>{label}</td><td><select aria-label={label} value={m[k]} disabled={no} onChange={x => set({ [k]: x.target.value })}>{of.map(([a, b]) => <option key={a} value={a}>{b}</option>)}</select></td></tr>;
    const flip = (label: string, k: 'person' | 'choice') => <tr><td>{label}</td><td><Toggle label={label} on={m[k]} disabled={no} onClick={() => set({ [k]: !m[k] })} /></td></tr>;
    return <Card title="Watermark on saved photos and videos">
      <LayerBar e={e} note="Choose who this is for: everyone, one zone or one plan. A creator’s own file never has a watermark." />
      {e.isLang ? <p className="note">A language can’t change the watermark. Pick everyone, a zone or a plan above.</p> : null}
      {bad ? <p className="small bad" role="alert">{bad}</p> : null}
      <table className="tbl"><tbody>
        <tr><td>Watermark</td><td><Toggle label="Watermark" on={on} disabled={e.isLang} onClick={() => set(on ? { enabled: false } : { enabled: true, brand: true })} /></td></tr>
        {flip('Creators may choose: switch their own off, and pick its parts and design', 'choice')}
        <tr><td>Name on the watermark</td><td><input aria-label="Name on the watermark" maxLength={30} value={m.name} disabled={no} onChange={x => set({ name: x.target.value })} /></td></tr>
        {flip('The creator’s @ID before the name', 'person')}
        {pick('Design', 'design', DESIGNS)}
        {pick('Date or time', 'date', DATES)}
        {pick('Place', 'place', WHERE)}
        {m.place === 'admin' ? <tr><td>Place to write</td><td><input aria-label="Place to write" maxLength={40} placeholder="Chennai" value={m.placeText} disabled={no} onChange={x => set({ placeText: x.target.value })} /></td></tr> : null}
        {pick('Where on the picture', 'position', PLACES)}
        <tr><td>Size</td><td><select aria-label="Watermark size" value={m.size <= 0.25 ? 0.12 : 0.3} disabled={no} onChange={x => set({ size: Number(x.target.value) })}><option value={0.12}>Small</option><option value={0.3}>Large</option></select></td></tr>
        <tr><td>Strength</td><td><input type="range" aria-label="Watermark strength" min={0.2} max={1} step={0.1} value={m.opacity} disabled={no} onChange={x => set({ opacity: Number(x.target.value) })} /> {Math.round(m.opacity * 100)}%</td></tr>
        <tr><td>Days it runs (India time). Empty: always</td><td className="row"><input type="date" aria-label="First day" value={m.from} disabled={no} onChange={x => set({ from: x.target.value })} /> to <input type="date" aria-label="Last day" value={m.to} disabled={no} onChange={x => set({ to: x.target.value })} /></td></tr>
      </tbody></table>
      <div aria-label="Watermark preview" style={{ width: 360, maxWidth: '100%', height: 210, marginTop: 12, borderRadius: 12, padding: 10, boxSizing: 'border-box', background: 'linear-gradient(135deg,#8FB4FF,#B9A6FF)', display: 'flex', alignItems: v, justifyContent: h }}>
        {on ? <span style={{ borderRadius: 14, padding: '5px 11px', fontSize: m.size <= 0.25 ? 11 : 14, fontWeight: 600, textAlign: 'center', opacity: 0.4 + 0.6 * m.opacity, ...(LOOK[m.design] ?? LOOK.pill)(m.opacity) }}>{markParts(m).join(' · ')}</span> : <span style={{ margin: 'auto', fontSize: 13 }}>No watermark</span>}</div>
    </Card>;
  }}</Gate>;
}
