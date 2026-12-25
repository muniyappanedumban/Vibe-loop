// All switches (R94 J3 F1/F2): what a switch really is when no layer sets it, and which feature keys are listed.
// The server's registry (/admin/features/registry) is the truth: an unset feature is its code default (almost always OFF), never "ON".
export type RegRow = { key: string; default: boolean; sensitivity?: 'normal' | 'money' | 'protected' };   // sensitivity: the server's registry (feature_registry)

/** A plain features.<key> (not a Hush / Glow side like "glow.x"), as it is set on config layers. */
export const isPlainKey = (k: string) => !k.includes('.');

/** Every feature key to list: the page's own list plus every plain key the server registry knows (so none is missing, e.g. savedSearches). */
export function featureKeys(own: readonly string[], reg: RegRow[] | null | undefined): string[] {
  const out = [...own]; const seen = new Set(own);
  for (const r of reg ?? []) if (isPlainKey(r.key) && !seen.has(r.key)) { seen.add(r.key); out.push(r.key); }
  return out.filter(k => !(k in PLANNED_SWITCHES));   // L1792: switches with no feature behind them stay in deadSwitches.ts, hidden from the lists
}

/** ON or OFF as the app will see it. A value set on a layer wins; unset = the registry default; not in the registry = OFF (safe). */
export function featureOn(v: unknown, k: string, reg: RegRow[] | null | undefined): boolean {
  if (typeof v === 'boolean') return v;
  return reg?.find(r => r.key === k)?.default === true;
}

/** The features part of the admin's config defaults, from the server registry: every plain key at its code default. Unknown keys stay
 *  unset (= OFF by featureOn). Was every FEATURE_KEYS key seeded true, which showed OFF switches as ON (R94 J3v2). */
export function registryDefaults(reg: RegRow[] | null | undefined): Record<string, boolean> {
  return Object.fromEntries((reg ?? []).filter(r => isPlainKey(r.key)).map(r => [r.key, r.default === true]));
}

import { DEAD_FEATURES, NOT_BUILT, PLANNED_SWITCHES } from './deadSwitches';
/** R114 / Question 61: features no code reads (kept true by backend/tests/test_dead_switches.py). Shown NOT CONNECTED and can't be switched. */
export const DEAD: ReadonlySet<string> = new Set([...DEAD_FEATURES, ...Object.keys(PLANNED_SWITCHES)]);
/** Why a NOT CONNECTED switch is there: what it is for and which lane connects it (L1792). */
export const deadNote = (k: string): string => NOT_BUILT[k] ? `NOT BUILT yet: ${NOT_BUILT[k]}. Changing it does nothing.` : PLANNED_SWITCHES[k] ? `NOT CONNECTED yet: ${PLANNED_SWITCHES[k]}.` : DEAD_NOTE;
export const DEAD_NOTE = 'NOT CONNECTED: nothing in the server, app or web reads this switch, so changing it would do nothing.';

/** The Games filter: `games`, `game_chess`, `gameRewards`, `brandGames`; not a word that only starts the same way (`gamerTag`). */
export const isGameSwitch = (k: string): boolean => /(?:^games?|Games?)(?![a-z])/.test(k);

/** Everything a feature depends on that is OFF now, also what those need in turn. A circle of needs ends. "sealed" never comes along: phones can't read it (backend turn_on.ALONE). */
export function offNeeds(key: string, reg: { key: string; dependsOn?: string[] }[], isOn: (k: string) => boolean): string[] {
  const out: string[] = []; const todo = [...(reg.find(r => r.key === key)?.dependsOn ?? [])];
  while (todo.length) { const k = todo.shift()!; if (k === key || out.includes(k) || isOn(k) || k === 'sealed' || k === 'sealedOnly') continue; out.push(k); todo.push(...(reg.find(r => r.key === k)?.dependsOn ?? [])); }
  return out;
}

/** UX 44: switches that are ON now and need this one, also through others. They stop working while it is off. */
export function onNeedsMe(key: string, reg: { key: string; dependsOn?: string[] }[], isOn: (k: string) => boolean): string[] {
  const out: string[] = []; const todo = [key];
  while (todo.length) { const k = todo.shift()!; for (const r of reg) if (r.key !== key && !out.includes(r.key) && r.dependsOn?.includes(k) && isOn(r.key)) { out.push(r.key); todo.push(r.key); } }
  return out;
}
/** UX 44: the line shown the moment a switch is pressed, naming what else is affected. '' when nothing else is. */
export function toggleNote(name: string, on: boolean, needs: string[], children: string[]): string {
  if (on && needs.length) return `${name}: also turned on, because it needs ${needs.join(', ')}.`;
  if (!on && children.length) return `Careful: ${children.join(', ')} ${children.length === 1 ? 'needs' : 'need'} ${name} and ${children.length === 1 ? 'stops' : 'stop'} working while it is off.`;
  return '';
}
