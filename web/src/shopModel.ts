// Small-shop ads (shop_ads.py): pure parts, tested in test/shopModel.test.ts. The server answers what is open; nothing here decides it.
export type Part = 'easy' | 'hold' | 'slots' | 'slotPrices' | 'age' | 'gender' | 'device' | 'readLang' | 'smallZones' | 'raji';
export type Slot = { id: string; name: string; from: string; to: string; cpm: number | null };
export type Options = { on: Record<Part, boolean>; slots: Slot[]; minBudget: number; cpm: number; radius: { enabled: boolean; minKm: number; maxKm: number };
  minSlotMinutes: number; maxZones: number; maxPins: number; holdsPerDay: number; minPeople: number; noAgeGender: string[] };
export type AdState = { key: string; label: string; by?: string; until?: number; nextAt?: number; reason?: string; heldMs?: number };
export type Circle = { lat: number; lng: number; km: number; label: string } | null;
export type Easy = { line: string; photo: string | null; how: 'circle' | 'pins'; circle: Circle; pins: string; budget: string; days: string; url?: string; brandId?: string };

export const shows = (o: Options | null | undefined, p: Part) => o?.on?.[p] === true;
export const pinsOf = (text: string) => [...new Set(text.split(/[\s,;]+/).filter(Boolean))];
const rs = (p: number) => `₹${(p / 100).toLocaleString('en-IN')}`;

/** The body for POST /business/ads/easy, or the first thing that is missing, in words. */
export function easyBody(d: Easy, o: Options, needsBrand = false): { body: Record<string, unknown> } | { problem: string } {
  const line = d.line.trim(), pins = pinsOf(d.pins), budget = Math.round(Number(d.budget.replace(/[₹,\s]/g, '')) * 100), days = Number(d.days);
  if (line.length < 3) return { problem: 'Write one line about what you offer' };
  if (!d.photo && line.length < 10) return { problem: 'Write at least 10 letters, or add a photo' };
  const url = (d.url ?? '').trim(); if (url && !/^https:\/\/\S+\.\S+$/.test(url)) return { problem: 'The website address starts with https://' };
  if (needsBrand && !d.brandId) return { problem: 'Choose the brand this ad is for' };
  if (d.how === 'circle' && !d.circle) return { problem: 'Tap the map to choose where your customers are' };
  if (d.how === 'pins' && !pins.length) return { problem: 'Add at least one PIN code' };
  if (d.how === 'pins' && pins.some(p => !/^[1-9]\d{5}$/.test(p))) return { problem: 'A PIN code has 6 digits' };
  if (d.how === 'pins' && pins.length > o.maxPins) return { problem: `At most ${o.maxPins} PIN codes` };
  if (!Number.isFinite(budget) || budget < o.minBudget) return { problem: `The smallest budget is ${rs(o.minBudget)}` };
  if (!Number.isInteger(days) || days < 1 || days > 90) return { problem: 'Choose 1 to 90 days' };
  const c = d.circle;
  return { body: { line, ...(d.photo ? { photo: d.photo } : {}), place: d.how === 'pins' ? { pins } : { lat: c!.lat, lng: c!.lng, km: c!.km, label: c!.label.slice(0, 80) }, budget, days, ...(url ? { url } : {}), ...(d.brandId ? { brandId: d.brandId } : {}) } };
}

/** "2 days 3 hours": how long an ad has been on hold. */
export function heldFor(ms: number | undefined): string {
  const h = Math.floor((ms ?? 0) / 3600_000), d = Math.floor(h / 24), n = (x: number, w: string) => `${x} ${w}${x === 1 ? '' : 's'}`;
  return d ? n(d, 'day') + (h % 24 ? ` ${n(h % 24, 'hour')}` : '') : h ? n(h, 'hour') : 'less than an hour';
}
/** Which buttons the hold card has. A stop by LoopVib has none. */
export const holdMode = (s: AdState | undefined): 'hold' | 'run' | 'stopped' | null =>
  !s ? null : s.key === 'running' || s.key === 'waiting' ? 'hold' : s.key === 'held' || s.key === 'held_until' ? 'run' : s.key === 'stopped' ? 'stopped' : null;
