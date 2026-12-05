// Admin switch audit (vibeloop7): an entry row or button to a stack screen shows only when that screen is on,
// the same rule as Gate (screens.<route> and its SECTION_SWITCH feature).
import { useConfig } from './config';
import { sectionOn } from './sectionSwitches';
export const useSectionOn = (route: string) => useConfig(s => (s.cfg.screens as any)?.[route] !== false && sectionOn(route, s.cfg.features as any));
