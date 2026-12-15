// Festival planner, offer maker, reach estimate and two versions (owner's yes 16 Dec): plain rules, the same as the app's mobile/src/lib/adTools.ts.
const DAY = 86_400_000, IST = 19_800_000;
export type FestStep = { step: 'show' | 'early' | 'greeting'; daysBefore: number; date: string; sells: boolean; past: boolean };
export type Festival = { id: string; name: string; date: string; daysAway: number; steps: FestStep[] };
export type Reach = { people: { min: number; max: number } | null; days: number; most: number; problems: string[]; why: string | null };
export type Version = { id: string; key: 'A' | 'B'; title: string; live: boolean; views: number | null; taps: number | null };
export type Test = { status: 'running' | 'ended' | 'chosen'; day: number; days: number; need: number; enough: boolean; ahead: 'A' | 'B' | null; use: string | null; versions: Version[] };
export type Versions = { test: Test | null; ads: { id: string; title: string; format: string }[]; maxDays: number };

export const dateText = (d: string) => new Date(`${d}T00:00:00Z`).toLocaleDateString('en-IN', { day: 'numeric', month: 'long', timeZone: 'UTC' });
export const awayText = (n: number) => n === 0 ? 'Today' : n === 1 ? 'Tomorrow' : n < 14 ? `In ${n} days` : n < 60 ? `In ${Math.round(n / 7)} weeks` : `In ${Math.round(n / 30)} months`;
export const stepTitle = (s: FestStep) => s.daysBefore ? `${s.daysBefore} days before` : 'On the day';
export const stepWords = (s: FestStep, f: string) => s.step === 'show' ? `Getting ready for ${f}? Come and see what we have.` : s.step === 'early' ? `Order early for ${f}. Message us to book yours.` : `Happy ${f} from all of us!`;
/** 10 in the morning, India time. */
export const postTime = (d: string) => Date.parse(`${d}T00:00:00Z`) - IST + 10 * 3_600_000;
export const canPlan = (s: FestStep, maxDays: number, now = Date.now()) => !s.past && postTime(s.date) > now + 600_000 && postTime(s.date) <= now + maxDays * DAY;

export type Offer = { what: string; price: string; until: string };
export const priceOf = (t: string): number | null => { const s = t.replace(/[₹,\s]/g, ''); if (!/^\d{1,7}(\.\d{1,2})?$/.test(s)) return null; const n = Number(s); return n > 0 ? n : null; };
export const priceText = (n: number) => `₹${n.toLocaleString('en-IN', n % 1 ? { minimumFractionDigits: 2 } : undefined)}`;
export const offerProblem = (o: Offer, photo: boolean) => !photo ? 'Add a photo of what you sell.' : o.what.trim().length < 2 ? 'Say what it is.' : priceOf(o.price) === null ? 'Write the price in rupees, like 60.' : null;
export const offerTitle = (o: Offer) => `${o.what.trim()} ${priceText(priceOf(o.price) ?? 0)}`;
export const offerLine = (o: Offer) => `${offerTitle(o)}${o.until.trim() ? `. Until ${o.until.trim()}` : ''}`.slice(0, 80);
/** The words on the picture, as the app draws them (canvas stickers). */
export const offerWords = (o: Offer) => [{ kind: 'text', value: offerTitle(o).slice(0, 60), x: 0.5, y: 0.74, scale: 1.4, color: '#FFFFFF' }, ...(o.until.trim() ? [{ kind: 'text', value: `Until ${o.until.trim()}`, x: 0.5, y: 0.86, scale: 0.9, color: '#FFFFFF' }] : [])];

export const peopleText = (r: Reach) => r.people ? `${r.people.min.toLocaleString('en-IN')} to ${r.people.max.toLocaleString('en-IN')}` : null;
export const noReach = (why: string | null) => why === 'few' ? 'Fewer than 1,000 people match, so we don’t show a number. Choose a bigger area to reach more people.'
  : why === 'small' ? 'This budget is too small for an estimate. Add to the budget or choose more days.' : why === 'place' ? 'Choose where to show it first.' : 'We don’t have enough data yet to say how many people may see it.';
export const tapsText = (v: Version) => v.views === null ? null : `${(v.taps ?? 0).toLocaleString('en-IN')} taps from ${v.views.toLocaleString('en-IN')} views`;
export function testText(t: Test): string {
  if (t.status === 'chosen') return `Only version ${t.versions.find(v => v.id === t.use)?.key ?? ''} is shown now.`;
  if (!t.enough) return t.status === 'running' ? `Not enough views yet. Each version needs ${t.need.toLocaleString('en-IN')}.` : `The test ended before each version had ${t.need.toLocaleString('en-IN')} views, so there is no result.`;
  return t.ahead ? `${t.ahead} is ahead.` : 'Too close to call. Both do about the same.';
}
/** What the easy ad asks the estimate with, or null while it isn't complete. The start is rounded to the hour. */
export function easyReach(body: { place?: Record<string, unknown>; budget?: number; days?: number } | null, now = Date.now()) {
  if (!body?.budget || !body.days || !body.place) return null; const a = Math.ceil(now / 3_600_000) * 3_600_000;
  return { budget: body.budget, startAt: a, endAt: a + body.days * DAY, placements: ['feed'], targeting: 'pins' in body.place ? { zone: { pins: body.place.pins } } : { radius: body.place } };
}
