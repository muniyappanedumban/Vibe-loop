/** VibeMap control centre: words and rules without a page (test/vibeMap.test.ts). */
export type Part = { key: string; name: string; on: boolean };
export type Service = { id: string; name: string; does: string; switches: Part[]; ready: boolean; why: string; use: { calls: number; failures: number; ms: number | null; here: boolean } | null };
export type Choice = { service: string; where: 'state' | 'city' | 'device'; name: string; say: string; on: boolean };
export type Center = { services: Service[]; running: { live: number; orders: number; rides: number }; problems: { service: string; say: string }[]; changes: { at: number; by: string; what: string; detail: string }[];
  google: { master: Part; parts: (Part & { id: string; stop: string | null })[]; key: boolean; perDay: number; price: number; perMonth: number; month: number; agreed: boolean; waiting: { by: string; at: number } | null; choices: Choice[]; perMinute: number; today: number; failures: number; ms: number | null; here: boolean; emergency: boolean } };

/** The first switch opens a service; on without what it needs is not "on". */
export const state = (s: Pick<Service, 'switches' | 'ready' | 'id'>): { word: string; tone: 'mint' | 'gray' | 'red' } => {
  const on = s.id === 'map' ? s.switches.every(x => x.on) : !!s.switches[0]?.on;
  return !on ? { word: 'off', tone: 'gray' } : s.ready ? { word: 'on', tone: 'mint' } : { word: 'on, not complete', tone: 'red' };
};
/** Where the longer settings of a service are. No setting is on two pages. */
const PAGES: Record<string, [string, string][]> = { map: [['#/location', 'Map background and name']], address: [['#/geo', 'India: states and PIN codes']], live: [['#/limits', 'Longest time']], track: [['#/shopdelivery', 'Delivery']], zones: [['#/zones', 'Zones']] };
export const helpFor = (id: string): [string, string][] => PAGES[id] ?? [['#/travel', 'Places and travel']];
export const limitProblem = (v: string): string => (/^\d{1,7}$/.test(v.trim()) ? '' : 'Type a whole number. 0 means Google is not asked.');

/** Rupees as typed, to paise; null when it is not an amount. */
export const paise = (v: string): number | null => (/^\d{1,7}(\.\d{1,2})?$/.test(v.trim()) ? Math.round(Number(v) * 100) : null);
export const rupees = (p: number): string => `₹${(p / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
/** How many questions the budget pays for: said beside the limits, so nobody has to count. */
export const budgetBuys = (perMonth: number, price: number): number => (price > 0 ? Math.floor(perMonth / price) : 0);
export const APPS: [string, string][] = [['android', 'Android'], ['ios', 'iPhone'], ['web', 'Website']];
export const HELP: [string, string][] = [
  ['How do I open the second map?', 'Save the key, then the three limits below, then switch Google Maps on. A second person of the finance staff reads the limits and says yes in Approvals. After that, switch on the parts you want.'],
  ['What if I raise a limit later?', 'Google is not asked until a second person says yes to the new limits: switch Google Maps off and on again. Lower limits hold at once.'],
  ['Can one town or one app have another source?', 'Yes. Choose the part, then the town, state or app. If two rules meet, the narrower one wins, as on All switches.'],
  ['Can the source change in the middle of a ride?', 'No. Roads, orders, rides and live locations are always VibeMap. Google only answers with words when our map has none.'],
  ['The street map does not load', 'Look at the list on top of this page: it says what is missing. People see a plain grid with names until it is back.'],
];
