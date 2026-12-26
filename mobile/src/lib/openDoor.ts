// Is a page open to this person? One rule for the page itself (components/Gate.tsx) and for the buttons that lead to it (scripts/babel-open-doors.js).
import { sectionOn } from './sectionSwitches';
import { routeSideOpen } from './sides';
import { pageItemsOn } from './catalogPages';
type Cfg = { screens?: Record<string, boolean>; features?: any; modules?: any; catalog?: { off?: Record<string, string[]> } };
export const pageOpen = (cfg: Cfg, key: string): boolean => cfg.screens?.[key] !== false && sectionOn(key, cfg.features) && routeSideOpen(cfg.modules, key) && pageItemsOn(key, cfg.catalog?.off);
/** May a button to this page be drawn? Always, unless admin turned "Hide buttons to pages that are off" on. A name that can't be read keeps its button. */
export const doorShown = (cfg: Cfg, name: () => unknown): boolean => {
  if (cfg.features?.hideOffButtons !== true) return true;
  try { const k = name(); return typeof k !== 'string' || pageOpen(cfg, k); } catch { return true; }
};
