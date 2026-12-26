// Small-shop ads (contract v1, .coord/ADS_TARGETING_14DEC.md): the pure half. Every choice shows only while GET /business/ads/options says it is on.
// Times are India time whatever the phone is set to: the server decides by the same clock.
import { num } from './locale';
export type Slot = { id: string; name: string; from: string; to: string; cpm: number | null };
export type AdOptions = { on: Partial<Record<'easy' | 'hold' | 'slots' | 'slotPrices' | 'age' | 'gender' | 'device' | 'readLang' | 'smallZones' | 'raji' | 'circle' | 'parts' | 'formatPage' | 'groups' | 'festival' | 'offer' | 'reach' | 'versions', boolean>>; /** the looks open to this business */ looks?: string[]; /** how many pages a story ad may have */ storyPages?: number; slots: Slot[]; minBudget: number; cpm: number;
  radius: { enabled: boolean; minKm: number; maxKm: number }; minSlotMinutes: number; maxZones: number; maxPins: number; holdsPerDay: number; minPeople: number; noAgeGender: string[]; /** what an ad may be about, by the admin: kinds closed now, and whether every ad has to say it */ about?: { closed: string[]; ask: boolean } };
export type AdState = { key: 'running' | 'waiting' | 'held' | 'held_until' | 'stopped' | 'review' | 'changes' | 'draft' | 'ended'; label: string; by?: string; until?: number; nextAt?: number; reason?: string; heldMs?: number };

const DAY = 86_400_000, IST = 19_800_000;
const DAYS = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'], MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const dayNo = (ms: number) => Math.floor((ms + IST) / DAY);
const hour = (h: number, m: number) => `${h % 12 || 12}${m ? `.${String(m).padStart(2, '0')}` : ''} ${h < 12 ? 'am' : 'pm'}`;
/** "6 pm" today, "tomorrow 6 am", "Friday 4 pm" this week, "25 Dec 4 pm" later. */
export function whenText(ms: number, now = Date.now()): string {
  const d = new Date(ms + IST), n = dayNo(ms) - dayNo(now), t = hour(d.getUTCHours(), d.getUTCMinutes());
  return n === 0 ? t : n === 1 ? `tomorrow ${t}` : n > 1 && n < 7 ? `${DAYS[d.getUTCDay()]} ${t}` : `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]} ${t}`;
}
/** "16:00" to "4 pm", as a slot's hours are written. */
export const clockText = (s: string) => { const [h, m] = s.split(':').map(Number); return hour(h % 24, m || 0); };
/** The next days a held ad can start again by itself: from the first minute of that day, not after the ad's last day. */
export function holdDays(endAt: number, now = Date.now(), count = 7): { at: number; label: string }[] {
  return Array.from({ length: count }, (_, i) => { const at = (dayNo(now) + 1 + i) * DAY - IST; return { at, label: i === 0 ? 'Tomorrow' : i < 6 ? DAYS[new Date(at + IST).getUTCDay()] : `${new Date(at + IST).getUTCDate()} ${MONTHS[new Date(at + IST).getUTCMonth()]}` }; }).filter(d => d.at < endAt);
}
export const heldDays = (s: AdState) => Math.max(0, Math.round((s.heldMs ?? 0) / DAY));
/** What the shop may press in this state. A stop by LoopVib can't be lifted here. */
export const mayHold = (s?: AdState | null) => s?.key === 'running' || s?.key === 'waiting';
export const mayRunAgain = (s?: AdState | null) => s?.key === 'held' || s?.key === 'held_until';

/** PIN codes as typed. `bad`: what isn't one, said back as it was written. */
export function pins(text: string, max: number): { list: string[]; problem: string | null } {
  const parts = text.split(/[\s,;]+/).filter(Boolean), bad = parts.find(p => !/^[1-9]\d{5}$/.test(p)), list = [...new Set(parts)];
  return { list, problem: bad ? `“${bad}” isn’t a PIN code. A PIN code has 6 digits.` : list.length > max ? `Up to ${max} PIN codes.` : null };
}
export const kmChoices = (r: { minKm: number; maxKm: number }) => { const l = [1, 3, 5, 10, 25].filter(k => k >= r.minKm && k <= r.maxKm); return l.length ? l : [r.minKm]; };
/** The next size with minus or plus: 1 km at a time up to 10, then 5, then 10; always inside the admin's smallest and widest. */
export function nextKm(km: number, up: boolean, r: { minKm: number; maxKm: number }): number {
  const s = up ? (km < 10 ? 1 : km < 50 ? 5 : 10) : km <= 10 ? 1 : km <= 50 ? 5 : 10; const n = up ? Math.floor(km / s) * s + s : Math.ceil(km / s) * s - s; return Math.min(r.maxKm, Math.max(r.minKm, n));
}
/** Pulling the edge: the finger is `px` from the middle of a circle drawn `r0` wide for `km0`. */
export const pullKm = (km0: number, r0: number, px: number, r: { minKm: number; maxKm: number }) => Math.min(r.maxKm, Math.max(r.minKm, Math.max(1, Math.round(km0 * px / Math.max(1, r0)))));
export const firstKm = (r: { minKm: number; maxKm: number }) => Math.min(Math.max(3, r.minKm), r.maxKm);

export type Easy = { line: string; url: string; /** chosen where the company keeps its budgets per brand */ brandId: string | null; needsBrand: boolean; hasPhoto: boolean; at: { lat: number; lng: number; label: string } | null; km: number; byPins: boolean; pins: string; budget: string; days: string; slots: string[] };
/** What RAJI understood goes in the form; what it didn't stays as it was. It never chooses the place and never saves or sends. */
export type RajiFill = { form: { line?: string; budget?: number; days?: number; slots?: string[] }; why: { field: string; text: string }[] };
export const fromRaji = (e: Easy, f: RajiFill['form']): Easy => ({ ...e, ...(f.line ? { line: f.line } : {}), ...(f.budget ? { budget: String(Math.round(f.budget / 100)) } : {}), ...(f.days ? { days: String(f.days) } : {}), ...(f.slots ? { slots: f.slots } : {}) });
/** A free ad or a gift from LoopVib (ads_free.py) in the easy form: no budget, and its own number of days. */
export type EasyFree = { days: number; giftId: string };
/** Why a step can't go on yet, or null. Steps: 0 what, 1 where, 2 how much. */
export function easyProblem(step: number, e: Easy, o: AdOptions, free: EasyFree | null = null): string | null {
  if (step === 0) {
    const n = e.line.trim().length, u = e.url.trim(); if (n < 3) return 'Write one line about what you sell.'; if (n < 10 && !e.hasPhoto) return 'Write at least 10 letters, or add a photo.';
    if (u && !/^https:\/\/\S+\.\S+$/.test(u)) return 'A website address starts with https://'; return e.needsBrand && !e.brandId ? 'Choose the brand this ad is for.' : null;
  }
  if (step === 1) { if (!e.byPins) return e.at ? null : 'Choose where your shop is.'; const p = pins(e.pins, o.maxPins); return p.problem ?? (p.list.length ? null : 'Type at least one PIN code.'); }
  if (step === 2) {
    const min = o.minBudget / 100, b = Number(e.budget), d = Number(e.days), most = free?.days ?? 90;
    if (!free && (!/^\d+$/.test(e.budget) || b < min)) return `The smallest budget is ₹${num(min, 3)}.`;
    return /^\d+$/.test(e.days) && d >= 1 && d <= most ? null : most === 1 ? 'This ad runs for 1 day.' : `Choose 1 to ${most} days.`;
  }
  return null;
}
/** What POST /business/ads/easy takes. All slots chosen is the same as none: all day. */
export const easyBody = (e: Easy, o: AdOptions, photo?: string, free: EasyFree | null = null) => ({ line: e.line.trim(), ...(photo ? { photo } : {}), ...(e.url.trim() ? { url: e.url.trim() } : {}), ...(e.needsBrand && e.brandId ? { brandId: e.brandId } : {}), place: e.byPins ? { pins: pins(e.pins, o.maxPins).list } : { lat: e.at!.lat, lng: e.at!.lng, km: e.km, label: e.at!.label.slice(0, 80) },
  ...(free ? { free: true, ...(free.giftId ? { giftId: free.giftId } : {}) } : { budget: Number(e.budget) * 100 }), days: Number(e.days), ...(o.on.slots && e.slots.length && e.slots.length < o.slots.length ? { slots: e.slots } : {}) });

/** The languages a person can say they read for ads, as the server takes them. */
export const AD_LANGS = ['en', 'hi', 'ta', 'te', 'kn', 'ml', 'mr', 'bn', 'gu', 'pa', 'or', 'as', 'ur'];
/** A small area drawn on the map: its corners in order. */
export type Area = { name: string; points: [number, number][] };
/** Why these corners aren't an area yet, or null. The server's own limits: India only, at least the smallest circle's km each way and that much ground. */
export function areaProblem(pts: [number, number][], minKm: number): string | null {
  if (pts.length < 3) return 'Add at least 3 corners.'; if (pts.length > 50) return 'Up to 50 corners.';
  if (pts.some(([a, b]) => a < 6 || a > 37.5 || b < 68 || b > 97.5)) return 'Choose places in India only.';
  const la = pts.map(p => p[0]), lo = pts.map(p => p[1]), k = Math.cos((Math.max(...la) + Math.min(...la)) / 2 * Math.PI / 180) * 111.32, xy = pts.map(([a, b]) => [b * k, a * 110.57]);
  const size = Math.abs(xy.reduce((n, [x, y], i) => { const [x2, y2] = xy[(i + 1) % xy.length]; return n + x * y2 - x2 * y; }, 0)) / 2;
  return (Math.max(...la) - Math.min(...la)) * 110.57 < minKm || (Math.max(...lo) - Math.min(...lo)) * k < minKm || size < minKm * minKm ? `Too small. Make it at least ${minKm} km across each way.` : null;
}

/** Who sees a full-form ad, and when. Empty everywhere means everybody, all day. */
export type Who = { kind: string; ages: string; from: string; to: string; gender: '' | 'women' | 'men'; devices: string[]; langs: string[]; slots: string[]; days: string[]; ownFrom: string; ownTo: string; areas: Area[] };
export const NO_WHO: Who = { kind: '', ages: '', from: '', to: '', gender: '', devices: [], langs: [], slots: [], days: [], ownFrom: '', ownTo: '', areas: [] };
/** Ready age groups; 65 stands for 65 and over. "own" opens the two fields. */
export const AGES: Record<string, [number, number]> = { '18 to 24': [18, 24], '25 to 34': [25, 34], '35 to 44': [35, 44], '45 to 54': [45, 54], '55 and over': [55, 65] };
export const WEEK = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'];
const ageOf = (w: Who): [number, number] | null => w.ages === 'own' ? [Number(w.from), Number(w.to)] : AGES[w.ages] ?? null;
/** "17:30", "17.30" or "17" as HH:MM, or null. */
export const clock = (s: string): string | null => { const m = /^(\d{1,2})(?:[:.](\d{2}))?$/.exec(s.trim()); return m && Number(m[1]) < 24 && Number(m[2] ?? 0) < 60 ? `${m[1].padStart(2, '0')}:${m[2] ?? '00'}` : null; };
const minutes = (c: string) => Number(c.slice(0, 2)) * 60 + Number(c.slice(3));
/** Jobs, property and loans go to everybody: age and gender can't be chosen for them. */
export const mayNarrow = (w: Who, o: AdOptions) => !w.kind || !o.noAgeGender.includes(w.kind);
export function whoProblem(w: Who, o: AdOptions, /** the ad's button opens a chat or a form */ asks = false): string | null {
  const g = !!o.on.gender && !!w.gender && mayNarrow(w, o);
  if (w.kind && o.about?.closed.includes(w.kind)) return 'LoopVib doesn’t take this kind of ad at the moment.';
  if (!w.kind && o.about?.ask) return 'Say what this ad is about.';
  if (!w.kind && (g || (o.on.age && w.ages))) return 'Say what this ad is about. An ad that chooses an age, or women or men, needs it.';
  if (g && asks) return 'An ad for women or men can’t open a chat or a form: you would learn what that person told us. Choose Everyone, or another goal.';
  const a = o.on.age && mayNarrow(w, o) ? ageOf(w) : null; if (a && !(Number.isInteger(a[0]) && Number.isInteger(a[1]) && a[0] >= 18 && a[1] <= 65 && a[0] <= a[1])) return 'Ages go from 18 to 65. 65 means 65 and over.';
  if (o.on.slots && (w.ownFrom || w.ownTo)) { const f = clock(w.ownFrom), t = clock(w.ownTo); if (!f || !t) return 'Write both hours, like 17:00 and 20:30.'; const n = (minutes(t) - minutes(f) + 1440) % 1440; if (n < o.minSlotMinutes) return `Choose at least ${o.minSlotMinutes} minutes.`; }
  return null;
}
/** The new keys of a campaign's targeting; a part that is off sends nothing. */
export function whoBody(w: Who, o: AdOptions): Record<string, unknown> {
  const a = ageOf(w), open = mayNarrow(w, o), f = clock(w.ownFrom), t = clock(w.ownTo), own = f && t ? [{ from: f, to: t }] : [], ids = w.slots.length < o.slots.length || own.length ? w.slots : [], days = w.days.length < 7 ? WEEK.filter(d => w.days.includes(d)) : [];
  return { ...(w.kind && (o.on.age || o.on.gender || o.about?.ask) ? { category: w.kind } : {}), ...(o.on.age && open && a ? { age: { min: a[0], max: a[1] } } : {}), ...(o.on.gender && open && w.gender ? { gender: w.gender } : {}), ...(o.on.device && w.devices.length ? { devices: w.devices } : {}), ...(o.on.readLang && w.langs.length ? { langs: w.langs } : {}),
    ...(o.on.smallZones && w.areas.length ? { areas: w.areas } : {}),
    ...(o.on.slots && (ids.length || own.length || days.length) ? { slots: { ...(ids.length ? { ids } : {}), ...(own.length ? { own } : {}), ...(days.length ? { days } : {}) } } : {}) };
}
export const anyWho = (o?: AdOptions | null) => !!o && !!(o.about?.ask || o.on.age || o.on.gender || o.on.device || o.on.readLang || o.on.slots || o.on.smallZones);
