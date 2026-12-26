// Effects engine on Ads Manager web (owner yes 26 Dec). Keyframes and classes: effects.css (the same file the admin uses). All OFF:
// an effect plays only while the main switch (effectsEngine), the Ads Manager side and the effect itself are on in /app-config, the person
// hasn't turned motion off here, and the device isn't a slow one (motionHeldBack). The stylesheet's prefers-reduced-motion stops everything.
// The definitions of the effects in use load when needed (GET /effects/defs), never the whole list. Pure parts are tested (test/effects.test.ts).
import keys from './motion/keys.json' with { type: 'json' };
import selectors from './motion/selectors.json' with { type: 'json' };
import { motionHeldBack, type Env } from './motion/runtime.ts';

export type Def = { id: string; family: string; preset: string; name: string; group: string; play: 'loop' | 'in' | 'once'; ms: number; it?: number | null; heavy: boolean;
  d3?: boolean | null; ov?: string | null; origin?: string | null; turns?: boolean | null; linear?: boolean | null; web?: string | null };
type Presets = { speed: [string, number][]; strength: [string, number][]; feel: [string, string][] };
type Fx = { sides?: Record<string, unknown>; groups?: Record<string, unknown>; families?: Record<string, unknown>; items?: Record<string, unknown>; speed?: unknown; strength?: unknown;
  places?: Record<string, { fx?: unknown; preset?: unknown } | null> };
type Cfg = { features?: Record<string, unknown>; motion?: { master?: unknown; effects?: Fx } } | null | undefined;
export const PRESETS: Presets = { speed: [['slow', 1.7], ['base', 1], ['fast', 0.55]], strength: [['soft', 0.55], ['mid', 1], ['bold', 1.8]], feel: [['smooth', 'cubic-bezier(.4,0,.2,1)'], ['spring', 'cubic-bezier(.34,1.56,.64,1)']] };

/** The named effect's family (fx_007_rise_in -> reveal.rise_in) comes with its definition; before that, a family id is its own family. */
export function switchedOn(e: Fx, id: string, family = id.split('~')[0]): boolean {
  for (const v of [e.items?.[id], e.families?.[family], e.groups?.[family.split('.')[0]]]) if (typeof v === 'boolean') return v;
  return false;
}
/** The engine runs here at all: main switch, motion master, the Ads Manager side, this person and this device. */
export function engineOn(cfg: Cfg, env: Env = {}): boolean {
  return cfg?.features?.effectsEngine === true && cfg?.motion?.master !== false && cfg?.motion?.effects?.sides?.ads === true && !motionHeldBack(env);
}
const num = (v: unknown, lo: number, hi: number) => (typeof v === 'number' && Number.isFinite(v) ? Math.min(hi, Math.max(lo, v)) : 1);
/** CSS custom properties and the keyframe for one play of an effect. `times` 'infinite' only for previews. */
export function vars(d: Def, cfg: Cfg, preset = d.preset, times?: number | 'infinite'): Record<string, string> {
  const [s, st, fe] = preset.split('-'); const e = cfg?.motion?.effects ?? {};
  const k = (PRESETS.strength.find(x => x[0] === st)?.[1] ?? 1) * num(e.strength, 0.3, 2);
  const ms = Math.round((d.ms * (PRESETS.speed.find(x => x[0] === s)?.[1] ?? 1)) / num(e.speed, 0.5, 2));
  const n = times ?? (d.play === 'loop' ? Math.min(8, Math.max(1, d.it ?? 3)) : 1);
  return { ...(d.web ? { animationName: d.web } : {}), '--d': `${ms}ms`, '--e': d.linear ? 'linear' : PRESETS.feel.find(x => x[0] === fe)?.[1] ?? 'ease', '--n': String(n),
    '--m': `${(9 * k).toFixed(1)}px`, '--k': k.toFixed(2), ...(d.origin ? { transformOrigin: d.origin } : {}) };
}
/** Ads Manager places (motion catalogue ads.*) with an effect assigned: config key -> the element's selector. */
const SEL: Record<string, string> = Object.fromEntries((keys as [string, string][]).map(([k], i) => [k, (selectors as [string, string, string][])[i]?.[2]]).filter(([, s]) => !!s));
export function assigned(cfg: Cfg, env: Env = {}): { place: string; fx: string; preset?: string }[] {
  if (!engineOn(cfg, env)) return [];
  return Object.entries(cfg?.motion?.effects?.places ?? {}).flatMap(([place, a]) => (place in SEL && a && typeof a.fx === 'string' ? [{ place, fx: a.fx, ...(typeof a.preset === 'string' ? { preset: a.preset } : {}) }] : []));
}
/** One rule per place whose effect is on and can play on the element itself (drawn layers need their own markup: those stay as today). */
export function placeRules(cfg: Cfg, defs: Record<string, Def>, env: Env = {}): string {
  const e = cfg?.motion?.effects ?? {};
  return assigned(cfg, env).map(({ place, fx, preset }) => {
    const d = defs[fx]; if (!d || !d.web || !switchedOn(e, fx, d.family)) return '';
    const v = vars(d, cfg, preset ?? d.preset);
    const decl = `animation:${v.animationName} var(--d) var(--e) var(--n) both;--d:${v['--d']};--e:${v['--e']};--n:${v['--n']};--m:${v['--m']};--k:${v['--k']}${v.transformOrigin ? `;transform-origin:${v.transformOrigin}` : ''}`;
    return `@media (prefers-reduced-motion:no-preference){${SEL[place]}{${decl}}}`;
  }).filter(Boolean).join('\n');
}
let last = '';
/** Puts the rules for the assigned places on the page, loading only the definitions it needs. */
export async function applyEffects(cfg: Cfg, load: (ids: string[]) => Promise<Record<string, Def>>, env: Env = {}) {
  if (typeof document === 'undefined') return;
  const want = [...new Set(assigned(cfg, env).map(a => a.fx))]; const sig = JSON.stringify([want, cfg?.motion?.effects ?? null, engineOn(cfg, env)]);
  if (sig === last) return; last = sig;
  let el = document.getElementById('lvfx-places') as HTMLStyleElement | null;
  const css = want.length ? placeRules(cfg, await load(want).catch(() => ({})), env) : '';
  if (!css) { el?.remove(); return; }
  if (!el) { el = document.createElement('style'); el.id = 'lvfx-places'; document.head.appendChild(el); }
  el.textContent = css;
}
