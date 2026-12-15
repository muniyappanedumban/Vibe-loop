/* R114 port (from e8454ee5f looks.tsx): the Look picker for Settings and the code that applies a stored look. Shown and applied only
   while the admin switch 'adworks.looks' is on (looksOn). Native radio buttons (keyboard + screen reader). Data in looksModel.ts. */
import { useEffect, useState } from 'react';
import { applySkyline, keepMode, keptMode, modesOf } from './skyline.ts';
import { PALETTES, PATTERNS, LOOK_COUNT, LOOK_KEY, DEFAULT_LOOK, parseLook, lookVars, type Look } from './looksModel.ts';

const VARS = ['--look-l', '--look-d', '--look-pat-l', '--look-pat-d'];
export function applyLook(l: Look | null) {
  const root = document.documentElement; const v = l ? lookVars(l) : null;
  for (const k of VARS) root.style.removeProperty(k);
  if (!v) { root.removeAttribute('data-look'); return; }
  for (const [k, x] of Object.entries(v)) root.style.setProperty(k, x);
  root.setAttribute('data-look', `${l!.p}.${l!.t}`);
}
const stored = () => { try { return parseLook(localStorage.getItem(LOOK_KEY)); } catch { return DEFAULT_LOOK; } };
/** Applies this browser's look while `on`; with the switch off, the standard look (whatever is stored is kept for later). */
export function useAppliedLook(on: boolean) { useEffect(() => { applyLook(on ? stored() : null); return () => applyLook(null); }, [on]); }

export function LookPicker() {
  const [look, setLook] = useState<Look>(stored);
  const pick = (l: Look) => { setLook(l); applyLook(l); try { localStorage.setItem(LOOK_KEY, JSON.stringify(l)); } catch { /* storage blocked: applies for this visit */ } };
  const pal = PALETTES.find(x => x.key === look.p) ?? PALETTES[0];
  return (
    <div className="card look"><h2>Look</h2>
      <p className="muted small">{LOOK_COUNT} looks: {PALETTES.length} colours × {PATTERNS.length} background patterns. Saved in this browser only. Every colour keeps text readable in light and dark mode.</p>
      <fieldset className="field"><legend className="field__label">Colour</legend><div className="look__row">{PALETTES.map(x =>
        <label key={x.key} className="look__opt"><input type="radio" name="look-p" checked={look.p === x.key} onChange={() => pick({ ...look, p: x.key })} />
          <span className="swatch" aria-hidden="true" style={{ background: `linear-gradient(135deg, ${x.light}, ${x.accent2})` }} />{x.name}</label>)}</div></fieldset>
      <fieldset className="field"><legend className="field__label">Background pattern</legend><div className="look__row">{PATTERNS.map(x => { const css = x.css(pal.light, pal.accent2);
        return <label key={x.key} className="look__opt"><input type="radio" name="look-t" checked={look.t === x.key} onChange={() => pick({ ...look, t: x.key })} />
          <span className="tile" aria-hidden="true" style={{ background: css === 'none' ? 'var(--bg)' : `${css}, var(--bg)` }} />{x.name}</label>; })}</div></fieldset>
      <button type="button" className="btn" onClick={() => pick(DEFAULT_LOOK)}>Use the standard look</button>
    </div>
  );
}

/** Light, dark or glass, as in the app and the admin panel (release 22 point 64). Shown only while Skyline is on and there is a choice. */
export function ModePick({ cfg }: { cfg: Parameters<typeof applySkyline>[0] }) {
  const ms = modesOf(cfg); const [m, setM] = useState(keptMode);
  if (ms.length < 2) return null;
  return <select className="modepick" aria-label="Look" value={(ms as string[]).includes(m) ? m : ''} onChange={e => { const v = e.target.value; keepMode(v); setM(v); applySkyline(cfg, undefined, v); }}>
    <option value="">Standard look</option>{ms.map(x => <option key={x} value={x}>{x[0].toUpperCase() + x.slice(1)}</option>)}</select>;
}
