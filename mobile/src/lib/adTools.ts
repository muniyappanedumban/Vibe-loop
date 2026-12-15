// Festival planner, offer maker, reach estimate and two versions (owner's yes 16 Dec): the pure half. Every part shows only while GET /business/ads/options says it is on.
import type { CanvasSticker } from '../components/CanvasText';

const DAY = 86_400_000, IST = 19_800_000;
const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
export type FestStep = { step: 'show' | 'early' | 'greeting'; daysBefore: number; date: string; sells: boolean; past: boolean };
export type Festival = { id: string; name: string; date: string; daysAway: number; allIndia: boolean; checkedOn: number; steps: FestStep[] };
export type Reach = { people: { min: number; max: number } | null; days: number; most: number; perDay: number | null; problems: string[]; why: string | null };
export type Version = { id: string; key: 'A' | 'B'; title: string; live: boolean; views: number | null; taps: number | null };
export type Test = { status: 'running' | 'ended' | 'chosen'; day: number; days: number; until: number; need: number; enough: boolean; ahead: 'A' | 'B' | null; use: string | null; versions: Version[] };
export type Versions = { test: Test | null; ads: { id: string; title: string; format: string }[]; maxDays: number };

// ---------------- festival planner ----------------
/** "26 January" */
export const dateText = (d: string) => `${Number(d.slice(8, 10))} ${MONTHS[Number(d.slice(5, 7)) - 1]}`;
export const awayText = (n: number) => n === 0 ? 'Today' : n === 1 ? 'Tomorrow' : n < 14 ? `In ${n} days` : n < 60 ? `In ${Math.round(n / 7)} weeks` : `In ${Math.round(n / 30)} months`;
export const stepTitle = (s: FestStep) => s.daysBefore ? `${s.daysBefore} days before` : 'On the day';
export const stepSub = (s: FestStep) => s.step === 'show' ? 'Show what you have' : s.step === 'early' ? 'Offer for early orders' : 'A greeting, no selling';
/** First words for a post. The shop changes them; a greeting names no price. */
export const stepWords = (s: FestStep, f: string) => s.step === 'show' ? `Getting ready for ${f}? Come and see what we have.` : s.step === 'early' ? `Order early for ${f}. Message us to book yours.` : `Happy ${f} from all of us!`;
/** 10 in the morning, India time. */
export const postTime = (d: string) => Date.parse(`${d}T00:00:00Z`) - IST + 10 * 3_600_000;
/** Which posts of the plan can still be planned: not past, at least ten minutes from now, and within the days the admin allows. */
export const canPlan = (s: FestStep, maxDays: number, now = Date.now()) => !s.past && postTime(s.date) > now + 600_000 && postTime(s.date) <= now + maxDays * DAY;

// ---------------- offer maker ----------------
export type Design = { key: string; name: string; lens: string; color: string; top: number };
/** Twelve poster looks: our own colour washes with the words in two places. No bundled pictures. */
export const DESIGNS: Design[] = [
  { key: 'plain', name: 'Plain', lens: 'none', color: '#FFFFFF', top: 0.14 }, { key: 'plainlow', name: 'Plain, low', lens: 'none', color: '#FFFFFF', top: 0.74 },
  { key: 'sun', name: 'Sun', lens: 'sunburst', color: '#FFFFFF', top: 0.14 }, { key: 'chai', name: 'Chai', lens: 'chai', color: '#FFF4C2', top: 0.74 },
  { key: 'mint', name: 'Mint', lens: 'mint', color: '#FFFFFF', top: 0.14 }, { key: 'rose', name: 'Rose', lens: 'rosegold', color: '#FFFFFF', top: 0.74 },
  { key: 'night', name: 'Night', lens: 'velvet', color: '#FFE08A', top: 0.74 }, { key: 'sea', name: 'Sea', lens: 'ocean', color: '#FFFFFF', top: 0.74 },
  { key: 'ember', name: 'Ember', lens: 'ember', color: '#FFF4C2', top: 0.14 }, { key: 'slate', name: 'Slate', lens: 'slate', color: '#FFFFFF', top: 0.14 },
  { key: 'gold', name: 'Gold', lens: 'diwali', color: '#FFE08A', top: 0.14 }, { key: 'green', name: 'Green', lens: 'pongal', color: '#FFFFFF', top: 0.74 },
];
/** until = the date and time as written on the poster: never "today", which would be wrong the next morning. */
export type Offer = { what: string; price: string; until: string };
/** A plain price in rupees: 60, 1,250 or 99.50. */
export const priceOf = (t: string): number | null => { const s = t.replace(/[₹,\s]/g, ''); if (!/^\d{1,7}(\.\d{1,2})?$/.test(s)) return null; const n = Number(s); return n > 0 ? n : null; };
export const priceText = (n: number) => `₹${n.toLocaleString('en-IN', n % 1 ? { minimumFractionDigits: 2 } : undefined)}`;
/** When it ends: today 6 pm only while that is still ahead. */
export function untilChoices(now = Date.now()): { label: string; text: string; at: number }[] {
  const day = Math.floor((now + IST) / DAY), at = (d: number, h: number) => (day + d) * DAY - IST + h * 3_600_000, week = new Date(now + IST).getUTCDay();
  return [{ label: 'Today, 6 pm', at: at(0, 18) }, { label: 'Today, 10 pm', at: at(0, 22) }, { label: 'Tomorrow, 10 pm', at: at(1, 22) }, ...(week === 0 || week === 6 ? [] : [{ label: 'Sunday, 10 pm', at: at(7 - week, 22) }])].filter(x => x.at > now + 1_800_000)
    .map(x => ({ ...x, text: `${dateText(new Date(x.at + IST).toISOString().slice(0, 10))}, ${x.label.split(', ')[1]}` }));
}
export function offerProblem(o: Offer, photo: boolean): string | null {
  if (!photo) return 'Add a photo of what you sell.'; if (o.what.trim().length < 2) return 'Say what it is.';
  if (priceOf(o.price) === null) return 'Write the price in rupees, like 60.'; return null;
}
export const offerTitle = (o: Offer) => `${o.what.trim()} ${priceText(priceOf(o.price) ?? 0)}`;
/** The one line the post, the story and the ad all say, so they never differ. */
export const offerLine = (o: Offer) => `${offerTitle(o)}${o.until ? `. Until ${o.until}` : ''}`.slice(0, 80);
export const offerWords = (o: Offer, d: Design): CanvasSticker[] => [{ kind: 'text', value: offerTitle(o).slice(0, 60), x: 0.5, y: d.top, scale: 1.4, color: d.color }, ...(o.until ? [{ kind: 'text' as const, value: `Until ${o.until}`, x: 0.5, y: d.top + 0.12, scale: 0.9, color: d.color }] : [])];

// ---------------- reach ----------------
/** What the estimate is asked for. The start is rounded to the hour, so typing doesn't ask again by the second. */
export const reachBody = (budget: number, days: number, targeting: Record<string, unknown>, placements: string[] = ['feed'], dailyCap: number | null = null, now = Date.now()) => {
  const a = Math.ceil(now / 3_600_000) * 3_600_000; return Number.isFinite(budget) && budget >= 100 && days >= 1 && days <= 90 && placements.length ? { budget: Math.round(budget), ...(dailyCap ? { dailyCap } : {}), startAt: a, endAt: a + days * DAY, placements, targeting } : null; };
export const peopleText = (r: Reach) => r.people ? `${r.people.min.toLocaleString('en-IN')} to ${r.people.max.toLocaleString('en-IN')}` : null;
/** Why there is no number, in plain words. */
export const noReach = (why: string | null) => why === 'few' ? 'Fewer than 1,000 people match, so we don’t show a number. Choose a bigger area to reach more people.'
  : why === 'small' ? 'This budget is too small for an estimate. Add to the budget or choose more days.' : why === 'place' ? 'Choose where to show it first.' : 'We don’t have enough data yet to say how many people may see it.';

// ---------------- two versions ----------------
export const tapsText = (v: Version) => v.views === null ? null : `${(v.taps ?? 0).toLocaleString('en-IN')} taps from ${v.views.toLocaleString('en-IN')} views`;
/** What the test says now. A leader is named only by the server, when both have enough views and the difference is clear. */
export function testText(t: Test): string {
  if (t.status === 'chosen') return `Only version ${t.versions.find(v => v.id === t.use)?.key ?? ''} is shown now.`;
  if (!t.enough) return t.status === 'running' ? `Not enough views yet. Each version needs ${t.need.toLocaleString('en-IN')}.` : `The test ended before each version had ${t.need.toLocaleString('en-IN')} views, so there is no result.`;
  return t.ahead ? `${t.ahead} is ahead.` : 'Too close to call. Both do about the same.';
}
