// Small-shop ads (shop_ads.py): pure parts, tested in test/shopModel.test.ts. The server answers what is open; nothing here decides it.
export type Part = 'easy' | 'hold' | 'slots' | 'slotPrices' | 'age' | 'gender' | 'device' | 'readLang' | 'smallZones' | 'circle' | 'raji' | 'parts' | 'formatPage' | 'groups' | 'festival' | 'offer' | 'reach' | 'versions';
export type Slot = { id: string; name: string; from: string; to: string; cpm: number | null };
export type Options = { on: Record<Part, boolean>; slots: Slot[]; minBudget: number; cpm: number; radius: { enabled: boolean; minKm: number; maxKm: number };
  minSlotMinutes: number; maxZones: number; maxPins: number; holdsPerDay: number; minPeople: number; noAgeGender: string[]; /** what an ad may be about, by the admin: kinds that are closed now, and whether every ad has to say it */ about?: { closed: string[]; ask: boolean }; /** the looks open to this business, by the admin's switches */ looks?: string[]; /** how many pages a story ad may have */ storyPages?: number };
export type AdState = { key: string; label: string; by?: string; until?: number; nextAt?: number; reason?: string; heldMs?: number };
export type Circle = { lat: number; lng: number; km: number; label: string } | null;
export type Easy = { line: string; photo: string | null; how: 'circle' | 'pins'; circle: Circle; pins: string; budget: string; days: string; url?: string; brandId?: string; slots?: string[] };
/** targeting.slots: the admin's times by id, the shop's own times, and the days. The server adds `list` (the times as they were when saved). */
export type Times = { ids: string[]; own: { from: string; to: string }[]; days: string[] };

export type RajiForm = { line?: string; budget?: number; days?: number; slots?: string[] };
/** What RAJI understood goes in the form; what it didn't stays as it was. */
export const fromRaji = (d: Easy, f: RajiForm): Easy => ({ ...d, ...(f.line ? { line: f.line } : {}), ...(f.budget ? { budget: String(f.budget / 100) } : {}), ...(f.days ? { days: String(f.days) } : {}), ...(f.slots ? { slots: f.slots } : {}) });
export const shows = (o: Options | null | undefined, p: Part) => o?.on?.[p] === true;
export const pinsOf = (text: string) => [...new Set(text.split(/[\s,;]+/).filter(Boolean))];
const rs = (p: number) => `₹${(p / 100).toLocaleString('en-IN')}`;

/** The body for POST /business/ads/easy, or the first thing that is missing, in words. */
/** free: the rules of the free ad or the gift that was chosen; then there is no budget and the days have their own limit. */
export function easyBody(d: Easy, o: Options, needsBrand = false, free: { days: number; giftId: string } | null = null): { body: Record<string, unknown> } | { problem: string } {
  const line = d.line.trim(), pins = pinsOf(d.pins), budget = Math.round(Number(d.budget.replace(/[₹,\s]/g, '')) * 100), days = Number(d.days);
  if (line.length < 3) return { problem: 'Write one line about what you offer' };
  if (!d.photo && line.length < 10) return { problem: 'Write at least 10 letters, or add a photo' };
  const url = (d.url ?? '').trim(); if (url && !/^https:\/\/\S+\.\S+$/.test(url)) return { problem: 'The website address starts with https://' };
  if (needsBrand && !d.brandId) return { problem: 'Choose the brand this ad is for' };
  if (d.how === 'circle' && !d.circle) return { problem: 'Tap the map to choose where your customers are' };
  if (d.how === 'pins' && !pins.length) return { problem: 'Add at least one PIN code' };
  if (d.how === 'pins' && pins.some(p => !/^[1-9]\d{5}$/.test(p))) return { problem: 'A PIN code has 6 digits' };
  if (d.how === 'pins' && pins.length > o.maxPins) return { problem: `At most ${o.maxPins} PIN codes` };
  if (!free && (!Number.isFinite(budget) || budget < o.minBudget)) return { problem: `The smallest budget is ${rs(o.minBudget)}` };
  const most = free?.days ?? 90; if (!Number.isInteger(days) || days < 1 || days > most) return { problem: most === 1 ? 'This ad runs for 1 day' : `Choose 1 to ${most} days` };
  const c = d.circle;
  return { body: { line, ...(d.photo ? { photo: d.photo } : {}), place: d.how === 'pins' ? { pins } : { lat: c!.lat, lng: c!.lng, km: c!.km, label: c!.label.slice(0, 80) }, ...(free ? { free: true, ...(free.giftId ? { giftId: free.giftId } : {}) } : { budget }), days, ...(d.slots?.length ? { slots: d.slots } : {}), ...(url ? { url } : {}), ...(d.brandId ? { brandId: d.brandId } : {}) } };
}

export const noTimes: Times = { ids: [], own: [], days: [] };
export const timesOf = (v: unknown): Times => { const s = (v ?? {}) as Partial<Times>; return { ids: s.ids ?? [], own: s.own ?? [], days: s.days ?? [] }; };
/** What is sent, or undefined when nothing was chosen (all day, every day). Half-filled own times are left out. */
export const timesOut = (t: Times) => { const own = t.own.filter(x => x.from && x.to); return t.ids.length || own.length || t.days.length ? { ...(t.ids.length ? { ids: t.ids } : {}), ...(own.length ? { own } : {}), ...(t.days.length ? { days: t.days } : {}) } : undefined; };
const clock = (v: string) => { const h = Number(v.slice(0, 2)); return `${h % 12 || 12}${v.slice(3) === '00' ? '' : `:${v.slice(3)}`} ${h < 12 ? 'am' : 'pm'}`; };
export const span = (x: { from: string; to: string }) => `${clock(x.from)} – ${clock(x.to)}${x.to < x.from ? ' (next day)' : ''}`;
const DAY_NAMES: Record<string, string> = { mon: 'Mon', tue: 'Tue', wed: 'Wed', thu: 'Thu', fri: 'Fri', sat: 'Sat', sun: 'Sun' };
/** "Evening (5 pm – 9 pm) · Mon, Tue" for a saved campaign; null when it runs all day. */
export function timesText(v: unknown): string | null {
  const s = v as { list?: { name: string; from: string; to: string }[]; own?: { from: string; to: string }[]; days?: string[] } | undefined; if (!s) return null;
  const all = (x: { from: string; to: string }) => x.from === '00:00' && x.to === '23:59';
  const parts = [...(s.list ?? []).map(x => `${x.name} (${span(x)})`), ...(s.own ?? []).map(x => all(x) ? 'all day' : span(x))];
  return parts.join(', ') + (s.days?.length ? ` · ${s.days.map(d => DAY_NAMES[d] ?? d).join(', ')}` : '');
}

/** Who an ad is for (targeting age, gender, devices, areas, category): each part shows only while its switch is on. */
export type Area = { name: string; points: [number, number][] };
export type People = { min: number; max: number; gender: '' | 'women' | 'men'; devices: string[]; areas: Area[]; category: string };
export const anyone: People = { min: 18, max: 65, gender: '', devices: [], areas: [], category: '' };
export const peopleOf = (t?: Record<string, unknown>): People => { const a = (t?.age ?? {}) as { min?: number; max?: number };
  return { min: a.min ?? 18, max: a.max ?? 65, gender: (t?.gender as People['gender']) ?? '', devices: (t?.devices as string[]) ?? [], areas: (t?.areas as Area[]) ?? [], category: String(t?.category ?? '') }; };
/** Ads for jobs, property and loans can't choose age or gender: those are left out, and the form says so. */
export const peopleOut = (p: People, noAgeGender: string[] = ['jobs', 'property', 'loans', 'finance_risky']) => { const open = !noAgeGender.includes(p.category);
  return { ...(p.category ? { category: p.category } : {}), ...(open && (p.min > 18 || p.max < 65) ? { age: { min: p.min, max: p.max } } : {}), ...(open && p.gender ? { gender: p.gender } : {}),
    ...(p.devices.length ? { devices: p.devices } : {}), ...(p.areas.length ? { areas: p.areas } : {}) }; };
export const DEVICES: [string, string][] = [['mobile', 'Phone'], ['tablet', 'Tablet'], ['computer', 'Computer'], ['android', 'Android'], ['iphone', 'iPhone'], ['web', 'Website']];
/** "Age 25 to 40 · Women · Phone · 2 areas", or null for everybody. */
export function peopleText(t?: Record<string, unknown>): string | null {
  const p = peopleOf(t), out: string[] = [];
  if (t?.age) out.push(p.max >= 65 ? `Age ${p.min} and over` : `Age ${p.min} to ${p.max}`);
  if (p.gender) out.push(p.gender === 'women' ? 'Women' : 'Men');
  if (p.devices.length) out.push(p.devices.map(d => DEVICES.find(x => x[0] === d)?.[1] ?? d).join(', '));
  if (p.areas.length) out.push(p.areas.map(a => a.name).join(', '));
  return out.length ? out.join(' · ') : null;
}

/** "2 days 3 hours": how long an ad has been on hold. */
export function heldFor(ms: number | undefined): string {
  const h = Math.floor((ms ?? 0) / 3600_000), d = Math.floor(h / 24), n = (x: number, w: string) => `${x} ${w}${x === 1 ? '' : 's'}`;
  return d ? n(d, 'day') + (h % 24 ? ` ${n(h % 24, 'hour')}` : '') : h ? n(h, 'hour') : 'less than an hour';
}
/** Which buttons the hold card has. A stop by LoopVib has none. */
export const holdMode = (s: AdState | undefined): 'hold' | 'run' | 'stopped' | null =>
  !s ? null : s.key === 'running' || s.key === 'waiting' ? 'hold' : s.key === 'held' || s.key === 'held_until' ? 'run' : s.key === 'stopped' ? 'stopped' : null;
/** Where an ad is shown, in words; '' = all India. */
export function placeText(t: Record<string, unknown>): string {
  const r = t.radius as { km?: number; minKm?: number; label?: string; lat?: number; lng?: number } | null | undefined, z = (t.zone ?? {}) as Record<string, string[] | undefined>; const out: string[] = [];
  const few = (v: string[] | undefined, one: string) => { if (v?.length) out.push(`${one} ${v.slice(0, 5).join(', ')}${v.length > 5 ? ` and ${v.length - 5} more` : ''}`); };
  if (r?.km) out.push(`${r.minKm ? `${r.minKm} to ${r.km}` : `Within ${r.km}`} km of ${r.label || 'the place you chose'}`);
  if (t.polygon) out.push('A map area you drew');
  few(z.pins, 'PIN codes'); few(z.states, 'States'); few(z.districts, 'Districts'); few(t.cities as string[] | undefined, 'Cities'); few(z.excludePins, 'Not PIN codes'); few(z.excludeStates, 'Not states'); few(z.excludeDistricts, 'Not districts');
  return out.join(' · ');
}

/** The next circle with minus or plus: 1 km at a time up to 10, then 5, then 10; always inside the admin's smallest and widest (same steps as the app). */
export function nextKm(km: number, up: boolean, r: { minKm: number; maxKm: number }): number {
  const s = up ? (km < 10 ? 1 : km < 50 ? 5 : 10) : km <= 10 ? 1 : km <= 50 ? 5 : 10; const n = up ? Math.floor(km / s) * s + s : Math.ceil(km / s) * s - s; return Math.min(r.maxKm, Math.max(r.minKm, n));
}
/** Pulling the edge: the pointer is `px` from the middle of a circle drawn `r0` wide for `km0`. */
export const pullKm = (km0: number, r0: number, px: number, r: { minKm: number; maxKm: number }) => Math.min(r.maxKm, Math.max(r.minKm, Math.max(1, Math.round(km0 * px / Math.max(1, r0)))));
