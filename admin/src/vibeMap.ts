/** VibeMap control centre: words and rules without a page (test/vibeMap.test.ts). */
export type Part = { key: string; name: string; on: boolean };
export type Service = { id: string; name: string; does: string; switches: Part[]; ready: boolean; why: string; use: { calls: number; failures: number; ms: number | null; here: boolean } | null };
export type Center = { services: Service[]; running: { live: number; orders: number; rides: number }; problems: { service: string; say: string }[]; changes: { at: number; by: string; what: string; detail: string }[];
  google: { master: Part; parts: (Part & { id: string; stop: string | null })[]; key: boolean; perDay: number; perMinute: number; today: number; failures: number; ms: number | null; here: boolean; emergency: boolean } };

/** The first switch opens a service; on without what it needs is not "on". */
export const state = (s: Pick<Service, 'switches' | 'ready' | 'id'>): { word: string; tone: 'mint' | 'gray' | 'red' } => {
  const on = s.id === 'map' ? s.switches.every(x => x.on) : !!s.switches[0]?.on;
  return !on ? { word: 'off', tone: 'gray' } : s.ready ? { word: 'on', tone: 'mint' } : { word: 'on, not complete', tone: 'red' };
};
/** Where the longer settings of a service are. No setting is on two pages. */
const PAGES: Record<string, [string, string][]> = { map: [['#/location', 'Map background and name']], address: [['#/geo', 'India: states and PIN codes']], live: [['#/limits', 'Longest time']], track: [['#/shopdelivery', 'Delivery']], zones: [['#/zones', 'Zones']] };
export const helpFor = (id: string): [string, string][] => PAGES[id] ?? [['#/travel', 'Places and travel']];
export const limitProblem = (v: string): string => (/^\d{1,7}$/.test(v.trim()) ? '' : 'Type a whole number. 0 means Google is not asked.');
