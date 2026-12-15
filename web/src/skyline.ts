// R190 Skyline on the Ads Manager website (vibeloop5). Shown only while the admin switch features.skyline is ON for this person
// (off by default: the site looks as today). Which mode: the admin's appearance.defaults.social when it is one of the allowed
// appearance.modes.social; glass only when the server lets it through (it strips glass for people without Skyline);
// otherwise "auto" = the browser's light or dark. Colours are the Glow tokens of mobile/src/theme/skyline.ts (the one token file), in index.css.
import { onDevSite, pickLook, savedLook } from './devModel.ts';
export type SkyWeb = 'light' | 'dark' | 'glass' | 'auto';
type Cfg = { features?: Record<string, unknown>; appearance?: { modes?: { social?: unknown }; defaults?: { social?: unknown } } } | null | undefined;

export function skylineMode(cfg: Cfg): SkyWeb | null {
  if (cfg?.features?.skyline !== true) return null;
  const allowed = Array.isArray(cfg.appearance?.modes?.social) ? (cfg.appearance!.modes!.social as unknown[]) : ['light', 'dark'];
  const d = cfg.appearance?.defaults?.social;
  if ((d === 'light' || d === 'dark' || d === 'glass') && allowed.includes(d)) return d;
  return 'auto';
}

/** Sets <html data-skyline="…"> (or removes it) for index.css. */
export function applySkyline(cfg: Cfg, root: { dataset: DOMStringMap } = document.documentElement): void {
  const dev = typeof location !== 'undefined' && onDevSite(location.hash.slice(1) || '/', location.hostname);   // the developer website: the person's own look, when the admin allows it
  const m = (dev ? pickLook(cfg, savedLook()) : null) ?? skylineMode(cfg);
  if (m) root.dataset.skyline = m; else delete root.dataset.skyline;
}
