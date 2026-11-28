/** 100 looks for Adworks = 10 colour palettes × 10 background patterns (owner 28 Nov: "100 different styles and patterns").
 *  Pure CSS variables + CSS gradients (no images, no extra downloads). The choice is kept on this device only.
 *  Every palette keeps text contrast on the surface (the surface/text pair never changes; only accent + pattern do). */
import { useEffect, useState } from 'react';

export const PALETTES: { key: string; name: string; brand: string; accent2: string }[] = [
  { key: 'vibeloop', name: 'VibeLoop (site)', brand: '#5b4cf5', accent2: '#2bd9a8' },
  { key: 'glow', name: 'Glow violet', brand: '#7b3fe4', accent2: '#ff5aa5' }, { key: 'peacock', name: 'Peacock', brand: '#0f7c8c', accent2: '#2bb39a' },
  { key: 'saffron', name: 'Saffron', brand: '#c25a00', accent2: '#f2a81d' }, { key: 'indigo', name: 'Indigo night', brand: '#3f33c9', accent2: '#5b9bff' },
  { key: 'lotus', name: 'Lotus pink', brand: '#b0306f', accent2: '#ff8fb8' }, { key: 'neem', name: 'Neem green', brand: '#2e7d32', accent2: '#8bc34a' },
  { key: 'marigold', name: 'Marigold', brand: '#a8570b', accent2: '#ffb300' }, { key: 'monsoon', name: 'Monsoon', brand: '#37598c', accent2: '#74b9d6' },
  { key: 'kumkum', name: 'Kumkum red', brand: '#b3261e', accent2: '#ff7043' }, { key: 'slate', name: 'Slate', brand: '#455a64', accent2: '#90a4ae' },
];
export const PATTERNS: { key: string; name: string; css: (a: string, b: string) => string }[] = [
  { key: 'plain', name: 'Plain', css: () => 'none' },
  { key: 'dots', name: 'Dots', css: a => `radial-gradient(${a}22 1.2px, transparent 1.4px) 0 0/18px 18px` },
  { key: 'grid', name: 'Grid', css: a => `linear-gradient(${a}14 1px, transparent 1px) 0 0/24px 24px, linear-gradient(90deg, ${a}14 1px, transparent 1px) 0 0/24px 24px` },
  { key: 'diagonal', name: 'Diagonal lines', css: a => `repeating-linear-gradient(45deg, ${a}12 0 2px, transparent 2px 14px)` },
  { key: 'waves', name: 'Soft waves', css: (a, b) => `radial-gradient(120% 60% at 50% 0%, ${a}18, transparent 60%), radial-gradient(120% 60% at 50% 100%, ${b}14, transparent 60%)` },
  { key: 'rangoli', name: 'Rangoli', css: (a, b) => `radial-gradient(circle at 25% 25%, ${a}20 0 3px, transparent 4px) 0 0/28px 28px, radial-gradient(circle at 75% 75%, ${b}20 0 3px, transparent 4px) 0 0/28px 28px` },
  { key: 'checks', name: 'Checks', css: a => `conic-gradient(${a}0f 25%, transparent 0 50%, ${a}0f 0 75%, transparent 0) 0 0/32px 32px` },
  { key: 'aurora', name: 'Aurora', css: (a, b) => `radial-gradient(40% 50% at 20% 20%, ${a}26, transparent 70%), radial-gradient(40% 50% at 80% 70%, ${b}22, transparent 70%)` },
  { key: 'stripes', name: 'Stripes', css: a => `repeating-linear-gradient(0deg, ${a}0d 0 10px, transparent 10px 20px)` },
  { key: 'paisley', name: 'Paisley glow', css: (a, b) => `radial-gradient(30% 40% at 10% 90%, ${b}20, transparent 70%), radial-gradient(25% 35% at 90% 10%, ${a}24, transparent 70%), radial-gradient(${a}18 1px, transparent 1.2px) 0 0/22px 22px` },
];
export const LOOK_COUNT = PALETTES.length * PATTERNS.length;   // 110 (VibeLoop site palette first = default)
const KEY = 'adworks.look';

export function applyLook(p: string, t: string) {
  const pal = PALETTES.find(x => x.key === p) ?? PALETTES[0]; const pat = PATTERNS.find(x => x.key === t) ?? PATTERNS[0];
  const r = document.documentElement.style;
  r.setProperty('--brand', pal.brand); r.setProperty('--accent2', pal.accent2); r.setProperty('--pattern', pat.css(pal.brand, pal.accent2));
}
export function useLook() {
  const [look, setLook] = useState<{ p: string; t: string }>(() => { const q = new URLSearchParams(location.search).get('look')?.split('.'); if (q?.length === 2) return { p: q[0], t: q[1] }; try { return JSON.parse(localStorage.getItem(KEY) || '') || { p: 'glow', t: 'plain' }; } catch { return { p: 'glow', t: 'plain' }; } });
  useEffect(() => { applyLook(look.p, look.t); try { localStorage.setItem(KEY, JSON.stringify(look)); } catch { /* private mode */ } }, [look]);
  return [look, setLook] as const;
}

/** Picker: 10 palette swatches × 10 pattern tiles = 100 looks. Keyboard + screen-reader friendly (radio groups). */
export function LookPicker() {
  const [look, setLook] = useLook(); const [open, setOpen] = useState(false);
  return (
    <div className="look">
      <button type="button" className="btn btn--icon" aria-expanded={open} aria-controls="look-panel" onClick={() => setOpen(!open)} title={`Look: ${LOOK_COUNT} styles`}>🎨<span className="sr">Change look</span></button>
      {open && <div className="look__panel card rise" id="look-panel" role="dialog" aria-label="Choose a look">
        <p className="small muted">{LOOK_COUNT} looks · {PALETTES.length} colours × {PATTERNS.length} patterns. Saved on this device.</p>
        <div role="radiogroup" aria-label="Colour" className="look__row">{PALETTES.map(x =>
          <button key={x.key} type="button" role="radio" aria-checked={look.p === x.key} title={x.name} className={'swatch' + (look.p === x.key ? ' swatch--on' : '')}
            style={{ background: `linear-gradient(135deg, ${x.brand}, ${x.accent2})` }} onClick={() => setLook({ ...look, p: x.key })}><span className="sr">{x.name}</span></button>)}</div>
        <div role="radiogroup" aria-label="Pattern" className="look__row">{PATTERNS.map(x => {
          const pal = PALETTES.find(y => y.key === look.p) ?? PALETTES[0];
          return <button key={x.key} type="button" role="radio" aria-checked={look.t === x.key} title={x.name} className={'tile' + (look.t === x.key ? ' tile--on' : '')}
            style={{ background: `${x.css(pal.brand, pal.accent2) === 'none' ? '' : x.css(pal.brand, pal.accent2) + ', '}var(--surface)` }} onClick={() => setLook({ ...look, t: x.key })}><span className="sr">{x.name}</span></button>; })}</div>
      </div>}
    </div>
  );
}
