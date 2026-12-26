// APPEAR-2 rules (row 534: per-module light/dark/system/schedule, every combination, admin control). Pure, tested in
// test/appearanceRules.test.ts; appearance.ts keeps the device storage and the reload.
export type Mode = 'light' | 'dark' | 'system' | 'schedule' | 'black' | 'glass';   // R90 Black (AMOLED) is a dark mode; R190 glass (Skyline only: the server lists it in appearance.modes only then)
export type Mod = 'social' | 'chat';
export const isMode = (v: unknown): v is Mode => v === 'light' || v === 'dark' || v === 'system' || v === 'schedule' || v === 'glass' || v === 'black';
const mins = (t: string) => { const [h, m] = t.split(':').map(Number); return h * 60 + m; };
/** Inside the dark-hours window (phone time); windows may cross midnight. from === to means never. */
export function inWindow(nowMin: number, from: string, to: string) { const f = mins(from), t = mins(to); return f === t ? false : f < t ? nowMin >= f && nowMin < t : nowMin >= f || nowMin < t; }
/** The mode a module starts with: the person's own choice, then the old single choice, then the admin default, then the built-in one. */
export function startMode(mod: Mod, own: unknown, legacy: unknown, adminDefault: unknown): Mode {
  return isMode(own) ? own : isMode(legacy) ? legacy : isMode(adminDefault) ? adminDefault : mod === 'chat' ? 'system' : 'light';
}
/** Whether a module is dark right now, for every mode. */
export const darkNow = (mode: Mode, systemDark: boolean, inDarkHours: boolean) => mode === 'dark' || mode === 'black' || mode === 'glass' || (mode === 'system' && systemDark) || (mode === 'schedule' && inDarkHours);
/** A choice the admin no longer allows for that module falls back (to the default on next start). Missing list = all allowed. */
export const stillAllowed = (mode: Mode, allowed?: Mode[] | null) => !allowed || allowed.includes(mode);
/** A saved choice counts only while the admin allows it; it stays saved, so it is back when the admin allows it again. Black has its own switch. */
export const inForce = (v: unknown, allowed?: Mode[] | null): Mode | null => (isMode(v) && (v === 'black' || stillAllowed(v, allowed)) ? v : null);
/** Admin split off: Glow and Hush must share one mode; the module being changed decides it for both. */
export function applyChoice(cur: Record<Mod, Mode>, change: Partial<Record<Mod, Mode>>, split: boolean): Record<Mod, Mode> {
  const next = { ...cur, ...change };
  if (split) return next;
  const v = change.social ?? change.chat ?? next.social; return { social: v, chat: v };
}
/** On start, with split off: one mode for both, Glow's (also when the admin's own defaults differ). */
export const startPair = (cur: Record<Mod, Mode>, split: boolean): Record<Mod, Mode> => (split || cur.chat === cur.social ? cur : { social: cur.social, chat: cur.social });
/** UX lane 1 density (features.lookDensity, OFF): Comfortable is today's spacing; Compact tightens padding, margins and gaps.
 *  Only while the admin's switch was on when the settings last came; otherwise every screen keeps today's spacing. */
export type Density = 'comfortable' | 'compact';
export const DENSITY_COMPACT = 0.85;
export const densityFactor = (d: unknown, allowed: boolean): number => (allowed && d === 'compact' ? DENSITY_COMPACT : 1);
