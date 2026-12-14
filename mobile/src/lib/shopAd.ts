// Small-shop ads (contract v1, .coord/ADS_TARGETING_14DEC.md): the pure half. Every choice shows only while GET /business/ads/options says it is on.
// Times are India time whatever the phone is set to: the server decides by the same clock.
export type Slot = { id: string; name: string; from: string; to: string; cpm: number | null };
export type AdOptions = { on: Partial<Record<'easy' | 'hold' | 'slots' | 'slotPrices' | 'age' | 'gender' | 'device' | 'readLang' | 'smallZones' | 'raji', boolean>>; slots: Slot[]; minBudget: number; cpm: number;
  radius: { enabled: boolean; minKm: number; maxKm: number }; minSlotMinutes: number; maxZones: number; maxPins: number; holdsPerDay: number; minPeople: number; noAgeGender: string[] };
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
export const firstKm = (r: { minKm: number; maxKm: number }) => Math.min(Math.max(3, r.minKm), r.maxKm);

export type Easy = { line: string; url: string; /** chosen where the company keeps its budgets per brand */ brandId: string | null; needsBrand: boolean; hasPhoto: boolean; at: { lat: number; lng: number; label: string } | null; km: number; byPins: boolean; pins: string; budget: string; days: string; slots: string[] };
/** Why a step can't go on yet, or null. Steps: 0 what, 1 where, 2 how much. */
export function easyProblem(step: number, e: Easy, o: AdOptions): string | null {
  if (step === 0) {
    const n = e.line.trim().length, u = e.url.trim(); if (n < 3) return 'Write one line about what you sell.'; if (n < 10 && !e.hasPhoto) return 'Write at least 10 letters, or add a photo.';
    if (u && !/^https:\/\/\S+\.\S+$/.test(u)) return 'A website address starts with https://'; return e.needsBrand && !e.brandId ? 'Choose the brand this ad is for.' : null;
  }
  if (step === 1) { if (!e.byPins) return e.at ? null : 'Choose where your shop is.'; const p = pins(e.pins, o.maxPins); return p.problem ?? (p.list.length ? null : 'Type at least one PIN code.'); }
  if (step === 2) {
    const min = o.minBudget / 100, b = Number(e.budget), d = Number(e.days);
    if (!/^\d+$/.test(e.budget) || b < min) return `The smallest budget is ₹${min.toLocaleString('en-IN')}.`;
    return /^\d+$/.test(e.days) && d >= 1 && d <= 90 ? null : 'Choose 1 to 90 days.';
  }
  return null;
}
/** What POST /business/ads/easy takes. All slots chosen is the same as none: all day. */
export const easyBody = (e: Easy, o: AdOptions, photo?: string) => ({ line: e.line.trim(), ...(photo ? { photo } : {}), ...(e.url.trim() ? { url: e.url.trim() } : {}), ...(e.needsBrand && e.brandId ? { brandId: e.brandId } : {}), place: e.byPins ? { pins: pins(e.pins, o.maxPins).list } : { lat: e.at!.lat, lng: e.at!.lng, km: e.km, label: e.at!.label.slice(0, 80) },
  budget: Number(e.budget) * 100, days: Number(e.days), ...(o.on.slots && e.slots.length && e.slots.length < o.slots.length ? { slots: e.slots } : {}) });
