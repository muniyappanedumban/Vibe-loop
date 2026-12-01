// R72 motions at run time: turns on exactly the motion keys the server says are on (/app-config motion, all OFF by default) by putting
// "mo-<key>" classes on <html>; motions.css does the rest, and only for people who haven't asked for reduced motion. Pure parts tested.
import catalogue from './catalogue.json' with { type: 'json' };
export const ALL_KEYS: string[] = (catalogue as { key: string }[]).map(m => m.key);
export const cls = (k: string) => 'mo-' + k.replace(/[^a-zA-Z0-9]+/g, '-');
type Cfg = { motion?: Record<string, unknown>; features?: Record<string, unknown> } | null | undefined;
/** Keys switched on: exactly true in cfg.motion (or in features, where some servers put switches). Unknown keys are ignored. */
export function enabledKeys(cfg: Cfg): string[] {
  const m = cfg?.motion ?? {}, f = cfg?.features ?? {};
  return ALL_KEYS.filter(k => m[k] === true || f[k] === true);
}
/** Puts the classes for the enabled keys on <html> and removes any that were turned off. */
export function applyMotion(cfg: Cfg, root: { classList: DOMTokenList } = document.documentElement) {
  const want = new Set(enabledKeys(cfg).map(cls));
  for (const c of Array.from(root.classList)) if (c.startsWith('mo-ads-') && !want.has(c)) root.classList.remove(c);
  for (const c of want) root.classList.add(c);
}
let watching = false;
/** "Header shadow" motions need to know whether the page has scrolled. One passive listener for the whole app. */
export function watchScroll() {
  if (watching || typeof window === 'undefined') return; watching = true;
  const set = () => document.documentElement.classList.toggle('mo-scrolled', window.scrollY > 4);
  addEventListener('scroll', set, { passive: true }); set();
}
