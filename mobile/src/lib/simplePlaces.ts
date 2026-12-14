// The tools the admin places in the simple app (admin page "Simple app", backend/app/simple_places.py ITEMS). The server sends
// cfg.simple = { home: id | null, tools: [id] } with everything this person may not use already left out. Pure, tested against the server's list.
import { sectionOn } from './sectionSwitches';
export type SimpleItem = { title: string; route: string; icon: string };
export const SIMPLE_ITEMS: Record<string, SimpleItem> = {
  ads: { title: 'Ads Manager', route: 'Business', icon: 'chart' }, rji: { title: 'RAJI', route: 'RjiAi', icon: 'spark' },
  shop: { title: 'Shop', route: 'VibeMarket', icon: 'shop' }, creator: { title: 'Creator tools', route: 'CreatorHub', icon: 'wand' },
  business: { title: 'Business', route: 'GlowBusiness', icon: 'shop' }, earnings: { title: 'Earnings', route: 'CashFlow', icon: 'cash' },
  insights: { title: 'Insights', route: 'Growth', icon: 'chart' }, travel: { title: 'Area guide', route: 'TravelGuide', icon: 'compass' },
  map: { title: 'City view', route: 'CityMap', icon: 'layers' }, trips: { title: 'Trips', route: 'Trips', icon: 'pin' },
  camera: { title: 'Live camera', route: 'LiveCamera', icon: 'camera' }, lessons: { title: 'Lessons', route: 'Learn', icon: 'book' },
};
export const PLACED_ROUTES = new Set(Object.values(SIMPLE_ITEMS).map(x => x.route));
type Cfg = { features?: Record<string, any>; simple?: { home?: string | null; tools?: string[] } | null };
/** A tool whose page the admin switched off isn't offered (a main switch, or the page's own switch). */
const open = (cfg: Cfg, x: SimpleItem) => !cfg.features || sectionOn(x.route, cfg.features);
/** Unknown ids (a newer server) are skipped. */
export const toolsFrom = (cfg: Cfg): SimpleItem[] => (cfg.simple?.tools ?? []).map(i => SIMPLE_ITEMS[i]).filter(x => !!x && open(cfg, x));
export const homeFrom = (cfg: Cfg): SimpleItem | null => [SIMPLE_ITEMS[cfg.simple?.home ?? '']].find(x => !!x && open(cfg, x)) ?? null;

// Simple app, Profile > Tools (APK 217 fault): these rows wait behind "More". Nothing is removed.
export const BEHIND_MORE = new Set(['CreatorInsights', 'Personas', 'Trips']);
export const shownInTools = (route: string, simple: boolean, more: boolean): boolean => !simple || more || !BEHIND_MORE.has(route);
