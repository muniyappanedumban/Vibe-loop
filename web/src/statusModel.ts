// Service status page (features.statusPage, OFF): what GET /status/public says, in plain words. The same switch shows the parts on the website's
// /status page. When the API answers 503 the page can't ask /app-config, so the last answer of the switch is remembered on this browser. Pure.
export type Level = 'operational' | 'info' | 'degraded' | 'outage' | 'maintenance';
export type Status = { overall: Level; parts: Record<string, Level>; checked: string[]; notices: { title: string; body?: string; level: Level; part?: string | null; until?: number | null; at?: number }[]; checkedAt: number };
export const KEY = 'lv.ads.statusPage';
export const OVERALL: Record<string, string> = { operational: 'No problems reported', degraded: 'Some parts are slow', outage: 'Some parts are not working', maintenance: 'LoopVib is being looked after. Back soon' };
export const LEVEL: Record<string, string> = { operational: 'Working', info: 'Working', degraded: 'Slow', outage: 'Not working', maintenance: 'Being looked after' };
export const PART: Record<string, string> = { api: 'Service', database: 'Saving and reading', realtime: 'Live updates', media: 'Photos and videos', payments: 'Payments', notifications: 'Notifications', calls: 'Calls' };
/** What to say about one part: a part nobody measured is never called working. Pure. */
export const partWord = (s: Status, k: string) => (s.parts[k] in LEVEL && LEVEL[s.parts[k]] === LEVEL.operational && !s.checked.includes(k) ? 'No problem reported' : LEVEL[s.parts[k]]);
/** The switch from /app-config, remembered for the moment the server can't be asked. Only true is kept. */
export function remember(features: Record<string, unknown> | null | undefined, store: Pick<Storage, 'setItem' | 'removeItem'>) {
  if (!features) return; try { if (features.statusPage === true) store.setItem(KEY, '1'); else store.removeItem(KEY); } catch { /* private mode */ }
}
export const remembered = (store: Pick<Storage, 'getItem'>): boolean => { try { return store.getItem(KEY) === '1'; } catch { return false; } };
/** Busy or being looked after: a 503, or a gateway that can't reach the service (502, 504). */
export const looksDown = (status: number | undefined) => status === 503 || status === 502 || status === 504;
/** The answer, checked: only known levels; anything else is no answer. */
export function readStatus(j: unknown): Status | null {
  const o = j as Status | null; if (!o || typeof o !== 'object' || !(o.overall in OVERALL) || typeof o.parts !== 'object') return null;
  return { overall: o.overall, parts: Object.fromEntries(Object.entries(o.parts).filter(([k, v]) => k in PART && v in LEVEL)), checked: Array.isArray(o.checked) ? o.checked.filter(x => typeof x === 'string') : [], notices: Array.isArray(o.notices) ? o.notices.filter(n => n && typeof n.title === 'string') : [], checkedAt: Number(o.checkedAt) || 0 };
}
