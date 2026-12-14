// R72 motions at run time: turns on exactly the motion keys the server says are on (/app-config motion, all OFF by default) by putting
// "mo-<key>" classes on <html>; motions.css does the rest, and only for people who haven't asked for reduced motion. Pure parts tested.
import keys from './keys.json' with { type: 'json' };
import na from './na.json' with { type: 'json' };
type Entry = { key: string; cfgKey: string; cfgArea: string };
const CAT: Entry[] = (keys as [string, string][]).map(([cfgKey, cfgArea]) => ({ key: cfgKey, cfgKey, cfgArea }));
/** The server's keys (vibeloop5's ONE motion registry: "ads.r72_ads_manager_web_<name>"), in catalogue order. */
export const ALL_KEYS: string[] = CAT.map(m => m.cfgKey);
/** R113 (vibeloop1 decision): places whose element doesn't exist on their screen (audit). Kept in the catalogue, never applied, even if switched on. */
export const NOT_APPLICABLE: Readonly<Record<string, { screen: string; reason: string }>> = na;
export const cls = (k: string) => 'mo-' + k.replace(/[^a-zA-Z0-9]+/g, '-');
type Cfg = { motion?: { master?: unknown; areas?: Record<string, unknown>; places?: Record<string, unknown> }; theme?: { social?: { motion?: { enabled?: unknown } } } } | null | undefined;
/** A motion is on only when its place is exactly true, its area isn't switched off, and the Theme Studio motion master isn't off
 *  (the existing motion config in /app-config). Reduced motion is handled by the stylesheet itself. */
export function enabledKeys(cfg: Cfg, env: Env = {}): string[] {
  if (cfg?.motion?.master === false || cfg?.theme?.social?.motion?.enabled === false || motionHeldBack(env)) return [];   // master: the admin's one switch for all motion (vibeloop5 5fb0019c3)
  const places = cfg?.motion?.places ?? {}, areas = cfg?.motion?.areas ?? {};
  return CAT.filter(m => places[m.cfgKey] === true && areas[m.cfgArea] !== false && !(m.cfgKey in NOT_APPLICABLE)).map(m => m.cfgKey);
}
/** R124 motion standard (web): the person's own switch, and automatic off on low-end devices, data saver and slow networks.
 *  Reduced motion is still handled by the stylesheet itself. */
export type Env = { personalOff?: boolean; saveData?: boolean; effectiveType?: string; cores?: number; memoryGb?: number };
export const MOTION_KEY = 'adworks.motion';
export function motionHeldBack(e: Env): boolean {
  return !!e.personalOff || !!e.saveData || /(^|-)2g$/.test(e.effectiveType ?? '') || (e.cores != null && e.cores <= 2) || (e.memoryGb != null && e.memoryGb <= 2);
}
export function browserEnv(): Env {
  if (typeof navigator === 'undefined') return {};
  const c = (navigator as unknown as { connection?: { saveData?: boolean; effectiveType?: string } }).connection;
  let personalOff = false; try { personalOff = localStorage.getItem(MOTION_KEY) === 'off'; } catch { /* storage blocked: treat as on */ }
  return { personalOff, saveData: c?.saveData, effectiveType: c?.effectiveType, cores: navigator.hardwareConcurrency, memoryGb: (navigator as unknown as { deviceMemory?: number }).deviceMemory };
}
/** Puts the classes for the enabled keys on <html> and removes any that were turned off. */
export function applyMotion(cfg: Cfg, root: { classList: DOMTokenList } = document.documentElement, env: Env = browserEnv()) {
  const want = new Set(enabledKeys(cfg, env).map(cls));
  for (const c of Array.from(root.classList)) if (c.startsWith('mo-ads-r72') && !want.has(c)) root.classList.remove(c);
  for (const c of want) root.classList.add(c);
}
let watching = false;
/** "Header shadow" motions need to know whether the page has scrolled. One passive listener for the whole app. */
export function watchScroll() {
  if (watching || typeof window === 'undefined') return; watching = true;
  const set = () => document.documentElement.classList.toggle('mo-scrolled', window.scrollY > 4);
  addEventListener('scroll', set, { passive: true }); set();
}
