// Going, or sending, with people on the way (server lift.py; lift and one switch for each kind, all OFF). Pure words and sums here, so they can be tested.
// The word "Lift" alone is an old name for "Boost this" in the app's word list: titles here say "Lifts", "Car lift" and so on.
import type { CancelRule } from '../shop/cancelRule';
import type { Times } from './orderTimes';
export type T = (k: string, en: string) => string;
export type Place = { lat: number; lng: number; name: string; text?: string };
export type Service = 'bike' | 'auto' | 'car' | 'way' | 'parcel';
export type Vehicle = { kind: string; name: string | null; colour: string | null; seats: number; plate?: string | null };
export type Driver = { id?: string; name: string; avatar?: string | null; stars: number | null; of: number; vehicle: Vehicle };
export type State = 'asking' | 'paying' | 'booked' | 'here' | 'riding' | 'done' | 'cancelled' | 'ended' | 'not_there';
export type Answer = Driver & { id: string; price: number };
export type Fee = { amount: number; gst: number } | null;
export type Pay = { payUrl?: string; orderId?: string; testMode?: boolean; amount?: number } | null;
export type Order = { id: string; number: string; side: 'person' | 'driver'; service: Service; state: State; at: number; seats: number; from: Place; to: Place; km: number; far: boolean; laterAt: number | null; until: number | null; price: number | null; offer: number | null; tripId: string | null; women: boolean;
  times?: Times; /** for the driver: is a code asked */ needs?: { start: boolean; end: boolean };
  why: string | null; steps: { to: string; at: number; who: string }[]; live: { lat: number; lng: number; at: number } | null; canCancel: boolean; fareParts?: { key: string; name: string; amount: number; minutes?: number }[]; waits?: { free: number; per: number; most: number }; kind?: string; fee?: number | null; feeGst?: number | null; driver?: Driver | null; code?: string | null; endCode?: string | null; answers?: Answer[]; asked?: number;
  /** these three come with the parts of others; without them nothing is drawn */ map?: { url: string; credit?: string } | null; chat?: string | null; /** false: it can be read, nothing is sent or called any more */ chatOpen?: boolean; /** cancelRules (OFF): the rule this lift was booked with, and how much of the fee comes back now */ cancel?: CancelRule; feeBackAmount?: number; /** the fee comes back if I cancel now */ feeBack?: boolean | null };
export type Home = { services: { key: Service; name: string; line: string }[]; parts: string[]; choices: { key: string; name: string; line: string; on: boolean }[]; state: string | null; district: string | null; running: Order[] };
export type Kind = { service: Service; km: number; minutes: number; about: boolean; far: boolean; least: number; most: number; fee: Fee; cancel?: CancelRule; freeNow: number | null; /** a kind of the admin's list, with at least so many seats */ kind?: string; kindName?: string; seats?: number; /** what waiting will add, said before the yes */ waits?: { free: number; per: number; most: number }; adds?: string[] };
export type Going = Driver & { tripId: string; service: Service; leaveAt: number; from: string; to: string; km: number; free: number; womenOnly: boolean; price: number; fee: Fee; cancel?: CancelRule; /** roughly where it goes, and from which to which piece the person rides along (wayTogether) */ way?: { line: [number, number][]; a: number; b: number } };
export type Found = { services: Kind[]; people: Going[]; offer: boolean; /** not here or not now, with the reason */ closed?: { service: Service; why: string }[] };

export const OVER: State[] = ['done', 'cancelled', 'ended', 'not_there'];
export const isOver = (s: State) => OVER.includes(s);
export const serviceName = (s: Service, t: T): string => ({ bike: t('app.lift.bike', 'Bike lift'), auto: t('app.lift.auto', 'Auto lift'), car: t('app.lift.car', 'Car lift'), way: t('app.lift.way', 'Own-way drop'), parcel: t('app.lift.parcel', 'Parcel') })[s] ?? s;
export const stateWord = (o: Pick<Order, 'state' | 'service'>, t: T): string => ({
  asking: t('app.lift.s_asking', 'Asking drivers'), paying: t('app.lift.s_paying', 'Pay the fee to book'), booked: t('app.lift.s_booked', 'Booked'), here: t('app.lift.s_here', 'The driver is here'),
  riding: o.service === 'parcel' ? t('app.lift.s_bringing', 'On the way to the door') : t('app.lift.s_riding', 'On the way'), done: o.service === 'parcel' ? t('app.lift.s_given', 'Given') : t('app.lift.s_done', 'Arrived'),
  cancelled: t('app.lift.s_cancelled', 'Cancelled'), ended: t('app.lift.s_ended', 'Nobody took it in time'), not_there: t('app.lift.s_not_there', 'One of you didn’t come') } as Record<string, string>)[o.state] ?? t('app.lift.s_unknown', 'Not known yet');
/** The names of the times, for the person and for the driver. */
export const timeNames = (o: Pick<Order, 'service' | 'side'>, t: T): Record<string, string> => ({ here: o.side === 'driver' ? t('app.lift.t_me', 'You at the pick up') : t('app.lift.t_here', 'Driver at the pick up'), start: t('app.lift.t_start', 'Start'), arrive: o.service === 'parcel' ? t('app.lift.t_given', 'At the door') : t('app.lift.t_arrive', 'Arrival') });
/** From 1 to 4 of the bar; null when it ended another way or is not booked yet. */
export const stepOf = (s: State): number | null => ({ booked: 1, here: 2, riding: 3, done: 4 } as Record<string, number>)[s] ?? null;
export const vehicleLine = (v: Vehicle | null | undefined): string => (v ? [v.colour, v.name].filter(Boolean).join(' ') : '');
export const starsLine = (d: { stars: number | null; of: number }, t: T): string => (d.stars === null || !d.of ? t('app.lift.no_stars', 'No stars yet') : t('app.lift.stars', '{s} stars from {n}').replace('{s}', d.stars.toFixed(1)).replace('{n}', String(d.of)));
/** 4 km, or "about 4 km" when the road isn't known. Minutes become hours from 60. */
export const wayLine = (km: number, minutes: number | null, about: boolean, t: T): string => {
  const m = minutes === null ? '' : minutes < 60 ? t('app.lift.min', '{n} min').replace('{n}', String(minutes)) : t('app.lift.hours', '{h} h {m} min').replace('{h}', String(Math.floor(minutes / 60))).replace('{m}', String(minutes % 60));
  const s = [`${km} km`, m].filter(Boolean).join(', '); return about ? t('app.lift.about', 'About {x}').replace('{x}', s) : s;
};
export type Sort = 'soon' | 'cheap' | 'stars';
export function sorted(people: Going[], by: Sort): Going[] {
  const f = by === 'cheap' ? (a: Going, b: Going) => a.price - b.price : by === 'stars' ? (a: Going, b: Going) => (b.stars ?? 0) - (a.stars ?? 0) : () => 0;
  return [...people].sort((a, b) => f(a, b) || a.leaveAt - b.leaveAt);
}
/** All together: the fare goes to the driver, the fee to us. Null while one of them isn't known. */
export const together = (price: number | null | undefined, fee: number | null | undefined): number | null => (price == null || fee == null ? null : price + fee);
/** The first time to plan: the next half hour that is at least an hour away. Then earlier and later by half an hour. */
export const HALF = 1_800_000;
export const firstTime = (now: number) => Math.ceil((now + 2 * HALF) / HALF) * HALF;
/** A chosen day keeps the clock time; a time that is gone becomes the first one that isn't. */
export function onDay(at: number, day: number, now: number): number { const d = new Date(at), n = new Date(day); n.setHours(d.getHours(), d.getMinutes(), 0, 0); return Math.max(n.getTime(), firstTime(now)); }
export function days(now: number, n = 7): number[] { return Array.from({ length: n }, (_, i) => { const d = new Date(now); d.setHours(12, 0, 0, 0); d.setDate(d.getDate() + i); return d.getTime(); }); }
export const sameDay = (a: number, b: number) => new Date(a).toDateString() === new Date(b).toDateString();
/** One key for one wish: sent again after a lost answer, it is the same order and not a second one. */
export const newKey = (now = Date.now(), r = Math.random) => `lk${now.toString(36)}${Math.floor(r() * 1e9).toString(36)}`;
export const seatsWord = (n: number, t: T): string => (n === 1 ? t('app.lift.one_seat', '1 seat') : t('app.lift.n_seats', '{n} seats').replace('{n}', String(n)));
export const freeWord = (n: number, t: T): string => (n === 1 ? t('app.lift.one_free', '1 seat free') : t('app.lift.free', '{n} seats free').replace('{n}', String(n)));
