// Effects engine (owner yes 26 Dec): who decides whether an effect plays at a place, and how fast and strong. Pure (test/effects.test.ts).
// Small on purpose: it is read with the config at start. The effect's movement itself (lib/effects/<group>.json) loads only when one plays
// (lib/effectsLoad.ts). Order, the first "no" wins:
//   the phone's Reduce Motion, plain mode or the person's own "less motion" (useMotion already said no) -> motion.master -> the side's motion switch
//   -> admin "reduced" and the person's motion choice (motionLevel) -> features.effectsEngine -> a low-end or low-battery phone (unless admin lets
//   heavy motion play there) -> the side (Glow, Hush, Ads Manager, Shop, Lift, RAJI, and web on the web app) -> the place's assignment
//   -> the single effect, its family, its group (the most exact one set wins; none set = OFF) -> money and reading guards.
import { motionLevel, NO_PICKS, type MotionMod, type MotionPicks } from './motionRules';

export const SIDES = ['glow', 'hush', 'ads', 'shop', 'lift', 'raji', 'web'] as const;
export type Side = typeof SIDES[number];
export const GROUPS = ['motion', 'reveal', 'vibe', 'loading', 'touch', 'ambient', 'feedback', '3d', 'kit'] as const;
export const SPEED: Record<string, number> = { slow: 1.7, base: 1, fast: 0.55 };
export const STRENGTH: Record<string, number> = { soft: 0.55, mid: 1, bold: 1.8 };
export const FEEL: Record<string, [number, number, number, number]> = { smooth: [0.4, 0, 0.2, 1], spring: [0.34, 1.56, 0.64, 1] };
export const PRESETS: string[] = Object.keys(SPEED).flatMap(a => Object.keys(STRENGTH).flatMap(b => Object.keys(FEEL).map(c => `${a}-${b}-${c}`)));
export const DEFAULT_PRESET = 'base-mid-smooth';
/** The 42 named effects of the approved demo and the family each one plays (same as backend/app/data/effects.json "named"). */
export const NAMED: Readonly<Record<string, string>> = {
  fx_001_float: 'motion.float', fx_002_breathe: 'motion.breathe', fx_003_orbit: 'motion.spin', fx_004_wobble: 'motion.wobble', fx_005_bounce: 'motion.bounce', fx_006_flip: 'motion.flip_y',
  fx_007_rise_in: 'reveal.rise_in', fx_008_wipe: 'reveal.wipe', fx_009_blur_in: 'reveal.blur_in', fx_010_stagger_letters: 'reveal.stagger_letters', fx_011_scale_pop: 'reveal.scale_in', fx_012_unfold: 'reveal.unfold',
  fx_013_equalizer: 'vibe.equalizer', fx_014_pulse_rings: 'vibe.pulse_rings', fx_015_waveform: 'vibe.waveform', fx_016_heartbeat: 'vibe.heartbeat', fx_017_vinyl_spin: 'vibe.vinyl_spin', fx_018_scrub_bar: 'vibe.scrub',
  fx_019_spinner: 'loading.spinner', fx_020_skeleton_shimmer: 'loading.skeleton_shimmer', fx_021_dot_jump: 'loading.dot_jump', fx_022_indeterminate_bar: 'loading.indeterminate', fx_023_morph_loader: 'loading.morph', fx_024_blink: 'loading.blink',
  fx_025_lift: 'touch.lift', fx_026_letter_spread: 'touch.letter_spread', fx_027_card_flip: 'touch.flip', fx_028_glow: 'touch.glow', fx_029__d_tilt: 'touch.tilt_3d', fx_030_shine_sweep: 'touch.shine_sweep',
  fx_031_aurora: 'ambient.aurora', fx_032_film_grain: 'ambient.film_grain', fx_033_scanline: 'ambient.scanline', fx_034_rising_particles: 'ambient.rising_particles', fx_035_grid_pan: 'ambient.grid_pan', fx_036_light_sweep: 'ambient.light_sweep',
  fx_037_error_shake: 'feedback.error_shake', fx_038_success_pop: 'feedback.success_pop', fx_039_toast: 'feedback.toast', fx_040_badge_ping: 'feedback.badge_ping', fx_041_confetti: 'feedback.confetti', fx_042_heart_beat: 'feedback.heart_beat',
};
/** fx_007_rise_in -> reveal.rise_in, reveal.wipe~fast-bold-spring -> reveal.wipe. A family name that isn't real is caught when it loads. */
export const familyOf = (id: string): string => NAMED[id] ?? id.split('~')[0];
export const groupOf = (id: string): string => familyOf(id).split('.')[0];
export const presetIn = (id: string): string | undefined => { const p = id.split('~')[1]; return p && PRESETS.includes(p) ? p : undefined; };

/** Which side a place belongs to. Shared places (both.*) follow the side the person is in now. */
export function sideOf(key: string, here: MotionMod = 'social'): Side {
  if (/raji|saathi/.test(key)) return 'raji';
  if (key.startsWith('lift.') || key.includes('.lift_')) return 'lift';
  if (/(^|[._])(shop|cart|kiosk|stash|wishlist|store|basket)([._]|$)|add_to_cart|order_status/.test(key)) return 'shop';
  if (key.startsWith('ads.')) return 'ads';
  if (key.startsWith('hush.')) return 'hush';
  if (key.startsWith('glow.')) return 'glow';
  return here === 'chat' ? 'hush' : 'glow';
}
/** Money places: never 3D, never heavy, never a turn or a celebration (a paid stamp shows only after the bank confirms, as today). */
export const moneyPlace = (key: string) => /(^|[._])(pay\w*|bank\w*|wallet\w*|refund\w*|checkout\w*|price\w*|upi|payout\w*|earn\w*|buy\w*|amount\w*|money\w*|coins?|credits?|invoice\w*|bills?|fees?|tips?|paid|rupee\w*)([._]|$)/.test(key);
/** Places that hold words people read: no turning and no 3D loop there (an entrance that ends flat is fine). */
export const textPlace = (key: string) => /text|title|caption|label|name|bubble|message|toast|banner|notice|hint|typing|word|letter|chip|quote|reply|comment|loading/.test(key);

type Fx = { sides?: Record<string, unknown>; groups?: Record<string, unknown>; families?: Record<string, unknown>; items?: Record<string, unknown>;
  speed?: unknown; strength?: unknown; presets?: Record<string, unknown>; places?: Record<string, { fx?: unknown; preset?: unknown } | null | undefined> };
export const effectsOf = (cfg: any): Fx => (cfg?.motion?.effects && typeof cfg.motion.effects === 'object' ? cfg.motion.effects : {});

/** The most exact switch that is set wins: the single effect, then its family, then its group. Nothing set = OFF. */
export function switchedOn(e: Fx, id: string): boolean {
  for (const v of [e.items?.[id], e.families?.[familyOf(id)], e.groups?.[groupOf(id)]]) if (typeof v === 'boolean') return v;
  return false;
}
export type Pick = { id: string; family: string; group: string; preset: string; speed: number; strength: number; side: Side };
export type Ask = { phone?: boolean; picks?: MotionPicks; here?: MotionMod; lowEnd?: boolean; web?: boolean };

/** Whether the engine runs at all on this phone for this side (also used by the delivered ad, which has no place). */
export function engineOn(cfg: any, side: Side, o: Ask = {}): boolean {
  if (o.phone) return false;
  if (cfg?.motion?.master === false) return false;
  const mod: MotionMod = side === 'hush' ? 'chat' : side === 'glow' ? 'social' : o.here ?? 'social';
  if (motionLevel(cfg, mod, o.picks ?? NO_PICKS, false) !== 'full') return false;
  if (cfg?.features?.effectsEngine !== true) return false;
  if (o.lowEnd && cfg?.motion?.heavyLowEnd !== true) return false;
  const e = effectsOf(cfg);
  if (e.sides?.[side] !== true) return false;
  return !(o.web && e.sides?.web !== true);
}
const num = (v: unknown, lo: number, hi: number) => (typeof v === 'number' && Number.isFinite(v) ? Math.min(hi, Math.max(lo, v)) : 1);

/** What plays at a place, or null for today's movement. */
export function effectPick(cfg: any, key: string, o: Ask = {}): Pick | null {
  const side = sideOf(key, o.here);
  if (!engineOn(cfg, side, o)) return null;
  const e = effectsOf(cfg); const a = e.places?.[key];
  if (!a || typeof a.fx !== 'string' || !switchedOn(e, a.fx)) return null;
  const id = a.fx; const family = familyOf(id);
  const preset = (typeof a.preset === 'string' && PRESETS.includes(a.preset) ? a.preset : undefined) ?? presetIn(id)
    ?? [e.presets?.[id], e.presets?.[family]].find((p): p is string => typeof p === 'string' && PRESETS.includes(p)) ?? DEFAULT_PRESET;
  return { id, family, group: groupOf(id), preset, speed: num(e.speed, 0.5, 2), strength: num(e.strength, 0.3, 2), side };
}
export const pickKey = (p: Pick | null) => (p ? [p.id, p.preset, p.speed, p.strength].join('|') : '');

/** A family's movement as stored in lib/effects/<group>.json. */
export type Def = { key: string; name: string; group: string; play: 'loop' | 'in' | 'once'; ms: number; it?: number; heavy: boolean; d3?: boolean; turns?: boolean;
  linear?: boolean; ov?: string; origin?: string; touch?: boolean; n: Record<string, [number, number][]> };
/** The guards that need the movement: heavy, 3D, turning and celebrating parts stay off money places; words never turn or loop in 3D. */
export function safeAt(key: string, d: Def, lowEnd = false, heavyLowEnd = false): boolean {
  if (d.heavy && lowEnd && !heavyLowEnd) return false;
  if (moneyPlace(key) && (d.heavy || d.d3 || d.turns || d.ov === 'confetti')) return false;
  if (textPlace(key) && (d.turns || (d.d3 && d.play === 'loop'))) return false;
  return true;
}
/** Time, size and feel of one play. Speed 2 = twice as fast; a loop plays a few times, never forever. */
export function timing(d: Def, p: Pick) {
  const [s, st, feel] = p.preset.split('-');
  return { ms: Math.round((d.ms * (SPEED[s] ?? 1)) / p.speed), k: (STRENGTH[st] ?? 1) * p.strength, bezier: d.linear ? null : FEEL[feel] ?? FEEL.smooth,
    times: d.play === 'loop' ? Math.min(8, Math.max(1, d.it ?? 3)) : 1 };
}
type Ch = [number, number][];
/** One channel of the movement, for Animated interpolate: transforms in px / deg / scale, how visible (loops never below one half). */
export function channel(c: string, pts: Ch, k: number, loop: boolean): { inputRange: number[]; outputRange: (number | string)[] } {
  const abs = c.endsWith('!'); const b = abs ? c.slice(0, -1) : c; const at = pts.map(p => p[0]);
  const out = pts.map(([, v]) => {
    if (b === 'tx' || b === 'ty') return v * 9 * k;
    if (b === 'r' || b === 'rx' || b === 'ry') return `${abs ? v : v * k}deg`;
    if (b === 's' || b === 'sx' || b === 'sy') return Math.max(0.02, abs ? v : 1 + v * k);
    return loop ? Math.max(0.5, v) : v;      // o
  });
  return { inputRange: at, outputRange: out };
}
export const TRANSFORM_ORDER = ['tx', 'ty', 'r', 'rx', 'ry', 's', 'sx', 'sy'] as const;
export const RN_PROP: Record<string, string> = { tx: 'translateX', ty: 'translateY', r: 'rotate', rx: 'rotateX', ry: 'rotateY', s: 'scale', sx: 'scaleX', sy: 'scaleY' };
