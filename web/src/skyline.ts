// R190 Skyline on the Ads Manager website (vibeloop5). Shown only while the admin switch features.skyline is ON for this person
// (off by default: the site looks as today). Which mode: the admin's appearance.defaults.social when it is one of the allowed
// appearance.modes.social; glass only when the server lets it through (it strips glass for people without Skyline);
// otherwise "auto" = the browser's light or dark. Colours are the Glow tokens of mobile/src/theme/skyline.ts (the one token file), in index.css.
import { onDevSite, pickLook, savedLook } from './devModel.ts';
export type SkyWeb = 'light' | 'dark' | 'glass' | 'auto';
type Cfg = { features?: Record<string, unknown>; appearance?: { modes?: { social?: unknown }; defaults?: { social?: unknown } } } | null | undefined;

/** The looks this person may choose on this website: only while Skyline is on, and glass only where the server allows it. */
export const modesOf = (cfg: Cfg): ('light' | 'dark' | 'glass')[] => { if (cfg?.features?.skyline !== true) return [];
  const a = Array.isArray(cfg.appearance?.modes?.social) ? (cfg.appearance!.modes!.social as unknown[]) : ['light', 'dark']; return (['light', 'dark', 'glass'] as const).filter(m => a.includes(m)); };
const KEPT = 'vibeloop.ads.mode';      // this browser's own choice; none = as the admin set it
export const keptMode = (): string => { try { return localStorage.getItem(KEPT) ?? ''; } catch { return ''; } };
export const keepMode = (m: string) => { try { if (m) localStorage.setItem(KEPT, m); else localStorage.removeItem(KEPT); } catch { /* private window: for this visit only */ } };

export function skylineMode(cfg: Cfg, own = ''): SkyWeb | null {
  if (cfg?.features?.skyline !== true) return null;
  const allowed = modesOf(cfg) as string[];
  if (allowed.includes(own)) return own as SkyWeb;
  const d = cfg.appearance?.defaults?.social;
  if ((d === 'light' || d === 'dark' || d === 'glass') && allowed.includes(d)) return d;
  return 'auto';
}

/** Sets <html data-skyline="…"> (or removes it) for index.css. */
export function applySkyline(cfg: Cfg, root: { dataset: DOMStringMap } = document.documentElement, own = keptMode()): void {
  const dev = typeof location !== 'undefined' && onDevSite(location.hash.slice(1) || '/', location.hostname);   // the developer website: the person's own look, when the admin allows it
  const m = (dev ? pickLook(cfg, savedLook()) : null) ?? skylineMode(cfg, own);
  if (m) root.dataset.skyline = m; else delete root.dataset.skyline;
  if (m && cfg?.features?.['adworks.ringLook'] === true) root.dataset.newlook = 'on'; else delete root.dataset.newlook;      // the new look (newlook.css), OFF until the admin turns it on
}
