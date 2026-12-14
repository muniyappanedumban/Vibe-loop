// Plain parts of the ad-zone form and the installs table (pages/AdZoneRules.tsx). Pure; test/adZoneForm.test.ts. Server: ad_zone_rules.py, installtrack.py.
export type Area = { states?: string[]; districts?: string[]; pins?: string[]; [k: string]: unknown };
export type ZoneRule = { id: string; name: string; on: boolean; area: Area; from?: number | null; to?: number | null; advertisers: string[]; products: string[]; placements: string[];
  mode: 'free' | 'paid'; dailyImpressions: number; note: string; shownToday: number };
export type ZoneForm = { id: string; name: string; on: boolean; area: Area; pins: string; from: string; to: string; advertisers: string; products: string; placements: string[]; mode: 'free' | 'paid'; cap: string; note: string };
export const PLACES: [string, string][] = [['feed', 'Feed'], ['explore', 'Explore'], ['flicks', 'Flicks'], ['blinks', 'Stories'], ['search', 'Search']];
const DAY = 86_400_000, IST = 19_800_000;
/** A day in India -> its first moment. */
export const dayStart = (d: string) => Date.parse(`${d}T00:00:00+05:30`);
export const dayText = (ms: number) => new Date(ms + IST).toISOString().slice(0, 10);
export const words = (s: string) => [...new Set(s.split(/[\s,;]+/).filter(Boolean))];
/** A new zone's id comes from its name; an id already in use gets a number, so a new zone never replaces another. */
export function idFor(name: string, used: string[]): string {
  const core = name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 32);
  const base = `z_${core.length >= 2 ? core : `zone${core}`}`; let id = base;
  for (let n = 2; used.includes(id); n++) id = `${base}-${n}`;
  return id;
}
export const emptyZone = (): ZoneForm => ({ id: '', name: '', on: false, area: {}, pins: '', from: '', to: '', advertisers: '', products: '', placements: [], mode: 'paid', cap: '', note: '' });
export const formOf = (z: ZoneRule): ZoneForm => ({ id: z.id, name: z.name, on: z.on, area: z.area ?? {}, pins: (z.area?.pins ?? []).join(', '), from: z.from ? dayText(z.from) : '', to: z.to ? dayText(z.to - 1) : '',
  advertisers: z.advertisers.join(', '), products: z.products.join(', '), placements: z.placements, mode: z.mode, cap: z.dailyImpressions ? String(z.dailyImpressions) : '', note: z.note ?? '' });
/** The form -> the body to send, or the one thing to put right. What the form doesn't show (places left out) is kept. */
export function bodyOf(f: ZoneForm): Record<string, unknown> | string {
  if (f.name.trim().length < 2) return 'Give the zone a name.';
  const pins = words(f.pins); const bad = pins.find(p => !/^[1-9]\d{5}$/.test(p)); if (bad) return `${bad} is not a PIN code.`;
  if (!f.area.states?.length && !f.area.districts?.length && !pins.length) return 'Choose a state or a district, or type PIN codes.';
  const from = f.from ? dayStart(f.from) : null, to = f.to ? dayStart(f.to) + DAY : null;      // the last day counts in full
  if (from && to && to <= from) return 'The last day is before the first day.';
  const cap = f.cap.trim() === '' ? 0 : Number(f.cap); if (!Number.isInteger(cap) || cap < 0 || cap > 1e9) return 'The daily limit is a whole number.';
  return { name: f.name.trim(), on: f.on, area: { ...f.area, pins }, from, to, advertisers: words(f.advertisers), products: words(f.products), placements: f.placements, mode: f.mode, dailyImpressions: cap, note: f.note.trim() };
}
export function areaText(a: Area, states: Map<string, string>): string {
  const n = (k: number, one: string, many: string) => k ? [`${k} ${k === 1 ? one : many}`] : [];
  return [...(a.states ?? []).map(s => states.get(s) ?? s), ...n(a.districts?.length ?? 0, 'district', 'districts'), ...n(a.pins?.length ?? 0, 'PIN code', 'PIN codes')].join(', ') || 'No place';
}
export const STAGES: [string, string][] = [['store', 'Store page'], ['install', 'Installed'], ['first_open', 'First open'], ['registration', 'Signed up'], ['verified', 'Verified'], ['first_action', 'First use'], ['return', 'Came back'], ['reengage', 'Returned from an ad']];
export const CLASSES: [string, string][] = [['paid', 'From paid ads'], ['house_cross', 'From our own ads'], ['external', 'From ads, nothing charged'], ['organic', 'Without an ad'], ['unattributed', 'Ad not proved'], ['invalid', 'Not valid']];
/** "TN:coimbatore" -> Coimbatore: the name until the state's list is open. */
export const districtText = (id: string) => (id.split(':')[1] ?? id).replace(/-/g, ' ').replace(/\b[a-z]/g, c => c.toUpperCase());
