/** Stays, tours, parking and vehicles: one request for all four (server: backend/app/mobility.py; switches travelListings, travelRequests, rentalRecord, OFF). Rules and words, apart from the screens; test/mobility.test.ts. */
import { paiseOf } from './chatToolRules';
import { rupeesOf } from './bizShopRules';
import { dayOf } from './shopBookRules';

export type Kind = 'stay' | 'tour' | 'parking' | 'vehicle';
export type Unit = 'night' | 'person' | 'hour' | 'day';
export type Listing = { id: string; kind: Kind; name: string; about: string; unit: Unit; pricePaise: number; many: number; guests: number; days: number; starts: string[]; closed: string[]; includes: string[]; pictures: string[]; terms: string; cancelHours: number; offerPct: number | null; offerUntil: string | null; area: string; lat: number; lng: number };
export type Mine = Listing & { licence: string; paused: boolean; state: 'new' | 'ok' | 'refused'; reason: string; at: number };
export type Near = Listing & { km: number; shop: { id: string; name: string } };
export type Hand = { km: number; fuel: number; photos: { url: string; see: string }[]; damage: { what: string; paise: number }[]; note: string; at: number; ok: boolean | null; words: string; licenceSeen?: boolean };
export type Deposit = { back: number; kept: number; why: string; ok: boolean | null; words: string };
export type Req = { id: string; number: string; side: 'mine' | 'shop'; kind: Kind; item: string; what: string; shop: { id: string; name: string }; with: string | null; from: number; until: number; many: number; people: number; totalPaise: number; depositPaise: number; terms: string; agreedAt?: number | null; state: string; why: string; note: string;
  code: string | null; moves: string[]; cancelUntil: number; late: boolean; steps: { s: string; by: string; at: number; why?: string }[]; place: { area: string; lat: number; lng: number } | null; record: { on: boolean; out: Hand | null; back: Hand | null; deposit: Deposit | null; todo: string[] } | null };

const DAY = 86_400_000, HOUR = 3_600_000;
export const KINDS: Exclude<Kind, 'vehicle'>[] = ['stay', 'tour', 'parking'];
export const unitsOf = (k: Kind): Unit[] => (k === 'stay' ? ['night'] : k === 'tour' ? ['person'] : ['hour', 'day']);
/** The start of an India day and hour, whatever the phone's own clock zone is. */
export const atOf = (day: string, hour = 12) => Date.parse(`${day}T${String(hour).padStart(2, '0')}:00:00+05:30`);
/** Hours that are still to come on this day. */
export const hoursOf = (day: string, now: number) => Array.from({ length: 24 }, (_, h) => h).filter(h => atOf(day, h) > now);
/** What the person chose as times, or null while something is missing. Stays: whole days. Tours: only the start. */
export function spanOf(kind: Kind, c: { day: string | null; hour: number | null; until: string | null; untilHour: number | null }): { from: number; until: number } | null {
  if (!c.day) return null;
  if (kind === 'tour') return { from: atOf(c.day), until: atOf(c.day) + DAY };      // the server knows how long the tour is
  if (!c.until) return null;
  if (kind === 'stay') return c.until > c.day ? { from: atOf(c.day), until: atOf(c.until) } : null;
  if (c.hour === null || c.untilHour === null) return null;
  const from = atOf(c.day, c.hour), until = atOf(c.until, c.untilHour); return until > from ? { from, until } : null;
}
export const nightsOf = (from: number, until: number) => Math.round((until - from) / DAY);
export const hoursBetween = (from: number, until: number) => Math.ceil((until - from) / HOUR);
/** Days from a start on, to choose the last one. */
export const daysAfter = (day: string, n: number, first = 0) => Array.from({ length: n }, (_, i) => dayOf(atOf(day) + (i + first) * DAY));

// ---------- the business's form ----------
export type Form = { id?: string; seen?: number; kind: Exclude<Kind, 'vehicle'>; name: string; about: string; unit: Unit; price: string; many: string; guests: string; days: string; starts: string[]; closed: string[]; includes: string; pictures: string[]; licence: string; terms: string; cancelHours: string; offer: string; offerUntil: string | null; area: string; lat: number | null; lng: number | null; paused: boolean };
export const emptyForm = (kind: Form['kind'], from?: Mine): Form => ({ kind, name: '', about: '', unit: unitsOf(kind)[0], price: '', many: '1', guests: '2', days: '1', starts: [], closed: [], includes: '', pictures: [], licence: from?.licence ?? '', terms: from?.terms ?? '', cancelHours: '24', offer: '', offerUntil: null, area: from?.area ?? '', lat: from?.lat ?? null, lng: from?.lng ?? null, paused: false });
export const formOf = (v: Mine): Form => ({ id: v.id, seen: v.at, kind: v.kind as Form['kind'], name: v.name, about: v.about, unit: v.unit, price: String(v.pricePaise / 100), many: String(v.many), guests: String(v.guests), days: String(v.days), starts: v.starts, closed: v.closed, includes: v.includes.join('\n'), pictures: v.pictures, licence: v.licence, terms: v.terms, cancelHours: String(v.cancelHours),
  offer: v.offerPct ? String(v.offerPct) : '', offerUntil: v.offerUntil, area: v.area, lat: v.lat, lng: v.lng, paused: v.paused });
const whole = (s: string, lo: number, hi: number) => /^\d+$/.test(s) && +s >= lo && +s <= hi;
export type Lack = 'name' | 'price' | 'many' | 'guests' | 'days' | 'starts' | 'licence' | 'cancel' | 'offer' | 'area' | 'place';
export function lackOf(f: Form): Lack | null {
  if (f.name.trim().length < 3) return 'name';
  if (!f.price.trim() || (paiseOf(f.price) ?? 0) < 100) return 'price';
  if (!whole(f.many, 1, 5000)) return 'many';
  if (f.kind === 'stay' && !whole(f.guests, 1, 50)) return 'guests';
  if (f.kind === 'tour' && !whole(f.days, 1, 60)) return 'days';
  if (f.kind === 'tour' && !f.starts.length) return 'starts';
  if (f.licence.trim().length < 4) return 'licence';
  if (!whole(f.cancelHours, 0, 720)) return 'cancel';
  if (!!f.offer.trim() !== !!f.offerUntil || (f.offer.trim() && !whole(f.offer, 1, 90))) return 'offer';
  if (f.area.trim().length < 3) return 'area';
  return f.lat === null || f.lng === null ? 'place' : null;
}
export const bodyOf = (f: Form) => ({ kind: f.kind, name: f.name.trim(), about: f.about.trim(), unit: f.unit, pricePaise: paiseOf(f.price)!, many: +f.many, guests: f.kind === 'stay' ? +f.guests : 1, days: f.kind === 'tour' ? +f.days : 1, starts: f.kind === 'tour' ? f.starts : [], closed: f.kind === 'tour' ? [] : f.closed,
  includes: f.includes.split('\n').map(x => x.trim()).filter(x => x.length > 1).slice(0, 20), pictures: f.pictures, licence: f.licence.trim(), terms: f.terms.trim(), cancelHours: +f.cancelHours, offerPct: f.offer.trim() ? +f.offer : null, offerUntil: f.offerUntil, area: f.area.trim(), lat: f.lat!, lng: f.lng!, paused: f.paused });

// ---------- words ----------
type Tr = (k: string, en: string) => string; const K = 'app.lib.mobility.';
export const kindWord = (k: Kind, t: Tr) => ({ stay: t(K + 'stay', 'Stay'), tour: t(K + 'tour', 'Tour'), parking: t(K + 'parking', 'Parking'), vehicle: t(K + 'vehicle', 'Vehicle') })[k];
export const unitWord = (u: Unit, t: Tr) => ({ night: t(K + 'night', 'a night'), person: t(K + 'person', 'a person'), hour: t(K + 'hour', 'an hour'), day: t(K + 'day', 'a day') })[u];
export const priceLine = (v: Pick<Listing, 'pricePaise' | 'unit' | 'offerPct' | 'offerUntil'>, t: Tr) => `${rupeesOf(v.offerPct ? v.pricePaise - Math.floor(v.pricePaise * v.offerPct / 100) : v.pricePaise)} ${unitWord(v.unit, t)}`;
export const stateWord = (r: Pick<Req, 'state' | 'kind' | 'late' | 'side'>, t: Tr) => r.state === 'out' ? (r.kind === 'vehicle' ? (r.late ? t(K + 's_late', 'Should be back by now') : t(K + 's_out', 'Handed over')) : t(K + 's_there', 'There now')) : (({ asked: r.side === 'shop' ? t(K + 's_you', 'Waiting for your answer') : t(K + 's_asked', 'Waiting for the business'), yes: t(K + 's_yes', 'Agreed'), no: t(K + 's_no', 'Not possible'), cancelled: t(K + 's_cancelled', 'Called off'), missed: t(K + 's_missed', 'Did not come'), done: t(K + 's_done', 'Finished') }) as Record<string, string>)[r.state] ?? r.state;
/** A late call-off is still possible before the start: the business's own rule is only said. */
export const lateToCancel = (r: Pick<Req, 'cancelUntil' | 'state'>, now: number) => r.state === 'yes' && now > r.cancelUntil;
