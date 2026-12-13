// The tools the admin places in the simple app (admin page "Simple app", backend/app/simple_places.py ITEMS). The server sends
// cfg.simple = { home: id | null, tools: [id] } with everything this person may not use already left out. Pure, tested against the server's list.
export type SimpleItem = { title: string; route: string; icon: string };
export const SIMPLE_ITEMS: Record<string, SimpleItem> = {
  ads: { title: 'Ads Manager', route: 'Business', icon: 'chart' }, rji: { title: 'RJI AI', route: 'RjiAi', icon: 'spark' },
  shop: { title: 'Shop', route: 'VibeMarket', icon: 'shop' }, creator: { title: 'Creator tools', route: 'CreatorHub', icon: 'wand' },
  business: { title: 'Business', route: 'GlowBusiness', icon: 'shop' }, earnings: { title: 'Earnings', route: 'CashFlow', icon: 'cash' },
  insights: { title: 'Insights', route: 'Growth', icon: 'chart' }, travel: { title: 'Area guide', route: 'TravelGuide', icon: 'compass' },
  map: { title: 'City view', route: 'CityMap', icon: 'layers' }, trips: { title: 'Trips', route: 'Trips', icon: 'pin' },
  camera: { title: 'Live camera', route: 'LiveCamera', icon: 'camera' }, lessons: { title: 'Lessons', route: 'Learn', icon: 'book' },
};
export const PLACED_ROUTES = new Set(Object.values(SIMPLE_ITEMS).map(x => x.route));
type Cfg = { simple?: { home?: string | null; tools?: string[] } | null };
/** Unknown ids (a newer server) are skipped. */
export const toolsFrom = (cfg: Cfg): SimpleItem[] => (cfg.simple?.tools ?? []).map(i => SIMPLE_ITEMS[i]).filter(Boolean);
export const homeFrom = (cfg: Cfg): SimpleItem | null => SIMPLE_ITEMS[cfg.simple?.home ?? ''] ?? null;
