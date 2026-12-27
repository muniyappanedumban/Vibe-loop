// Drivers of the shop and the buyer's map (server: shop_drivers.py; switches shop, shopDrivers, shopLiveMap, all OFF). Only rules here, no phone: test/shopDriver.test.ts.
import type { Needs, Times } from './types';
export type Paper = { id: string | null; kind: string; state: 'missing' | 'added' | 'accepted' | 'renewing' | 'again' | 'ended'; until: number | null; reason: string | null };
export type Me = { state: 'draft' | 'waiting' | 'open' | 'refused' | 'paused' | 'blocked'; vehicle: 'two' | 'three' | 'four' | 'truck'; works: string[]; allowed: string[]; pin: string; town: string; km: number; helper: { name: string; phone: string } | null; ownOf: string | null;
  online: boolean; onSince: number | null; reason: string | null; sentAt: number | null; papers: Paper[]; missing: string[]; cannot: string | null; places: boolean; maxKm: number; atOnce: number };
export type At = { lat: number; lng: number; mock?: boolean; fixAt?: number };
export type Wishes = { leave: boolean; noBell: boolean; call: boolean; noBag: boolean; openBox?: boolean; landmark: string };
export type JobState = 'open' | 'taken' | 'picked' | 'at_door' | 'delivered' | 'going_back' | 'came_back' | 'cancelled';
export type Home = { rings?: number; rangAt?: number; waitUntil?: number; neighbour?: 'asked' | 'yes' | 'no' };
/** Proof of a parcel (parcelProof, OFF). photo: one at the door is a must. done: the stages that have a photo. */
export type ParcelProofOf = { photo: boolean; done: string[]; takenBy: string | null };
export type Job = { proof?: ParcelProofOf; id: string; work: string; state: JobState; from: string; area: string; trip: number | null; minutes: number | null; away: number | null; packets: number; cashPaise: number; cashAt?: 'picked' | 'delivered'; cashTo?: 'store' | 'loopvib'; payPaise: number | null; dueAt: number | null; sameWay?: boolean; /** shopStreetFee (OFF): homes of one street that share a delivery fee; the same run = one trip */ street?: { run: string; orders: number };
  fromAddress?: string; fromAt?: At | null; to?: { name?: string; address?: string; note?: string; counter?: boolean; wishes?: Partial<Wishes> } | null; toAt?: At | null; home?: Home | null; steps?: { to: string; at: number }[]; number?: string | null; times?: Times | null; needs?: Needs; /** no code is asked at this door, so a photo is the proof */ needsPhoto?: boolean; photoThere?: boolean; /** the buyer said they have it, or our team allowed it */ codeFree?: boolean; /** our team put it first */ first?: boolean };
/** A job of another app of ours (own_apps.py): its own server says who has it. next: the steps that are possible now. */
export type AppJob = { id: string; source: string; sourceName: string; kind: 'order' | 'parcel' | 'ride'; number?: string | null; state: string; total?: number | null; answerBy?: number | null; title: string; from?: string | null; to?: string | null; minutes?: number | null; url?: string | null; next: string[] };
export const APP_STEP: Record<string, string> = { accept: 'Take it', refuse: 'Not now', ready: 'I am ready', picked_up: 'I have it', done: 'Done' };
export const APP_KIND: Record<string, string> = { order: 'Order', parcel: 'Parcel', ride: 'Ride' };
export type Jobs = { online: boolean; running: Job[]; free: Job[]; apps?: AppJob[]; offerSeconds: number; atOnce: number; waitMinutes: number; rings: number };
/** My driver day (driver_day.py). known: false = nothing earned is known yet, so no amount is shown as zero. */
export type More = { goal: number | null; typed: number; earned: number; known: boolean; left: number; busy: [number, number] | null; remind: ({ kind: 'paper'; paper: string; until: number } | { kind: 'break'; hours: number })[] };
export type LiftDay = { lifts: number; parcels: number; km: number; pricePaise: number; feePaise: number; items: { id: string; number: string; service: string; from: string; to: string; km: number; pricePaise: number | null; feePaise: number | null; at: number }[] };
export type Day = { lift?: LiftDay | null; more?: More | null; day: string; trips: Record<string, number>; cashPaise: number; cashStore?: number; payPaise: number | null; back: number; minutes: number; weekMinutes: number; costs: { what: string; paise: number; at: number }[]; jobs: { id: string; work: string; from: string; area: string; state: JobState; at: number; cashPaise: number }[] };
export type Track = { ref: string; state: JobState; from: string; steps: { to: string; at: number; why?: string | null }[]; driver: { name: string; vehicle: string | null; speaks?: string[] | null } | null; dueAt: number | null; late: boolean; metres: number | null; minutes: number | null; /** where they go now; the minutes are to there */ to: 'store' | 'home' | null; byRoad: boolean; store: At | null; live: (At & { at: number }) | null;
  map: { url: string; credit?: string } | null; home: At | null; code: string | null; cashPaise: number; wishes: Partial<Wishes> | null; neighbour: string | null; got?: boolean };

export const WORKS: [string, string, string][] = [['stores', 'Stores', 'Groceries and shop orders'], ['food', 'Food', 'Home cooks and kitchens'], ['parcels', 'Parcels', 'From one person to another'], ['rides', 'Rides', 'People who need a lift']];
export const PAPER: Record<string, { name: string; why: string; kinds: string[] }> = {
  driving_licence: { name: 'Driving licence', why: 'For the vehicle you use', kinds: ['driving_licence'] }, vehicle_papers: { name: 'Vehicle papers', why: 'Registration of your vehicle', kinds: ['vehicle_papers'] },
  vehicle_insurance: { name: 'Insurance', why: 'It must still run', kinds: ['vehicle_insurance'] }, vehicle_photos: { name: 'Vehicle photos', why: 'Front, back, left and right', kinds: ['vehicle_photos'] },
  identity: { name: 'Proof of who you are', why: 'One of four papers', kinds: ['aadhaar', 'pan', 'voter_id', 'passport'] }, bank: { name: 'Bank account or UPI', why: 'Where your money goes', kinds: [] } };
export const MISSING: Record<string, string> = { works: 'the work you want', pin: 'your PIN code', helper: 'someone to call in trouble' };
export const missingLine = (m: string[]) => m.map(k => MISSING[k] ?? PAPER[k]?.name.replace(/^[A-Z]/, c => c.toLowerCase()) ?? k).join(', ');

export const far = (m: number | null) => (m == null ? null : m < 950 ? `${Math.max(50, Math.round(m / 50) * 50)} m` : `${(m / 1000).toFixed(m < 9950 ? 1 : 0)} km`);
export const hours = (min: number) => (min < 60 ? `${min} min` : `${Math.floor(min / 60)} h ${min % 60 ? `${min % 60} min` : ''}`.trim());
/** The line under a free job: what a person needs before saying yes. */
export const offerLine = (j: Job) => [j.away == null ? '' : `${far(j.away)} to the store`, j.trip == null ? '' : `${far(j.trip)} to bring, about ${j.minutes} min`].filter(Boolean).join(', then ');
export const cashLeft = (d: Day) => d.cashPaise;

/** What the big button does next, and its name. */
export const NEXT: Partial<Record<JobState, { to: JobState; name: string }>> = { taken: { to: 'picked', name: 'I have it' }, picked: { to: 'at_door', name: 'I am at the door' }, at_door: { to: 'delivered', name: 'Handed over' }, going_back: { to: 'came_back', name: 'Store has it back' } };
export const STATE: Record<JobState, string> = { open: 'Waiting for a driver', taken: 'Go to the store', picked: 'On the way', at_door: 'At the door', delivered: 'Delivered', going_back: 'Take it back', came_back: 'Back at the store', cancelled: 'Cancelled' };
export const BUYER: Record<string, string> = { open: 'Packed, looking for a driver', taken: 'Driver goes to the store', picked: 'On the way to you', at_door: 'At your door', delivered: 'Delivered', going_back: 'Going back to the store', came_back: 'Back at the store', cancelled: 'Cancelled', late: 'Running late' };
export const WHY: Record<string, string> = { rain: 'Rain', traffic: 'Traffic', store: 'Store still packing', vehicle: 'Vehicle trouble', other: 'Something else' };
export const WISH: [keyof Omit<Wishes, 'landmark'>, string][] = [['leave', 'Leave it at the door'], ['noBell', "Don't ring the bell"], ['call', 'Call me when you arrive'], ['noBag', 'No plastic bag'], ['openBox', 'Open the box at my door']];
export const wishLines = (w?: Partial<Wishes> | null) => (w ? [...WISH.filter(([k]) => w[k]).map(([, n]) => n), w.landmark ? `Look for: ${w.landmark}` : ''].filter(Boolean) : []);

/** Nobody at home: what may happen now. The server has the same rule; here it only names the reason a button is grey. */
export function homeNow(h: Home | null | undefined, cash: number, now: number, rings: number) {
  const n = h?.rings ?? 0, wait = h?.waitUntil ? Math.max(0, Math.ceil((h.waitUntil - now) / 1000)) : null, again = h?.rangAt ? Math.max(0, Math.ceil((h.rangAt + 30_000 - now) / 1000)) : 0;
  return { rings: n, wait, canRing: again === 0, again, canNeighbour: cash === 0 && !h?.neighbour, neighbour: h?.neighbour ?? null, canBack: n >= rings && wait === 0 };
}
export const clock = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
export const running = (j: { state: JobState }) => ['taken', 'picked', 'at_door', 'going_back'].includes(j.state);
/** The free job to show on the whole screen: the first one this person has not put away. */
export const nextOffer = (free: Job[], away: string[]) => free.find(j => !away.includes(j.id)) ?? null;
export const rupees = (text: string): number | null => { const v = text.trim().replace(/,/g, ''); if (!/^\d{1,6}(\.\d{1,2})?$/.test(v)) return null; return Math.round(Number(v) * 100) || null; };
/** "Tell my person": the phone's own message app writes it, the person sends it. LoopVib sends nothing. */
export const helpText = (kind: 'accident' | 'wrong' | 'place', link: string) => `${kind === 'accident' ? 'I had an accident and need help.' : kind === 'wrong' ? 'Something feels wrong. Please call me.' : 'This is where I am.'}${link ? ` ${link}` : ''}`;

export const hourWord = (h: number) => `${h % 12 || 12} ${h % 24 < 12 ? 'am' : 'pm'}`;
export const goalPart = (m: More) => (m.goal ? Math.min(1, Math.max(0, m.earned / m.goal)) : 0);
/** What the phone says about a new job: only what is on the screen, never a name or a door. */
export const spoken = (j: Job, say: { job: string; to: string; cash: string }) => [say.job.replace('{f}', j.from), j.area ? say.to.replace('{t}', j.area) : '', j.cashPaise ? say.cash.replace('{a}', String(Math.round(j.cashPaise / 100))) : ''].filter(Boolean).join('. ');
/** shopFailReasons: why a driver brings it back (shop_drivers.FAIL). Nobody at home keeps its rings and waiting; the others go back at once. */
export const FAIL: [string, string][] = [['nobody', 'Nobody at home'], ['address', 'Address not found'], ['refused', 'The buyer refused it'], ['unsafe', 'Not safe here'], ['other', 'Something else']];
