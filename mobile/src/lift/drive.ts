// Lifts, the driver's side: rules and sums, no phone (test/liftDrive.test.ts). Server: lift.py and lift_drive.py, all OFF.
import type { Order, Service, T } from '../lib/lift';
export type Pt = { lat: number; lng: number };
export type Photo = { url: string; see: string };
export type Car = { id: string; kind: 'bike' | 'auto' | 'car'; name: string; colour: string; plate: string; seats: number; helmets: number; photos: Photo[]; works: Service[]; perKm: number | null; parcelKg: number; state: 'draft' | 'waiting' | 'open' | 'refused' | 'paused'; reason: string | null; why: string | null };
export type Cars = { items: Car[]; kinds: { key: Car['kind']; seats: number; works: Service[] }[]; open: Service[]; prices: Partial<Record<Service, { least: number; most: number }>>; most: number; photosLeast: number; join: string; rides: boolean };
export type Asked = { id: string; answer: 'rang' | 'yes'; service: Service; from: string; to: string; fromAt?: Pt | null; toAt?: Pt | null; km: number; far: boolean; seats: number; laterAt: number | null; until: number; offer: number | null; price: number | null; suggest: number; least: number; most: number;
  parcel: { size?: string; kg?: number; what?: string } | null; women: boolean; person: { name: string }; tripId: string | null };
export type Work = { asked: Asked[]; running: Order[]; map?: { url: string; credit?: string } | null };
export type Trip = { id: string; state: 'open' | 'going' | 'done' | 'cancelled'; from: Pt & { name: string }; to: Pt & { name: string }; km: number; leaveAt: number; seats: number; free: number; perKm: number; parcels: boolean; women: boolean; vehicleId: string; people: { id: string; number: string; name?: string; state: string; seats: number; service: Service }[] };

/** Kilometres by road to the pick up, from the phone's own place: a straight line and a third more. The pick up is only known to about a kilometre before the yes. */
export function awayKm(at: Pt | null, to?: Pt | null): number | null {
  if (!at || !to) return null; const r = Math.PI / 180, h = Math.sin((to.lat - at.lat) * r / 2) ** 2 + Math.cos(at.lat * r) * Math.cos(to.lat * r) * Math.sin((to.lng - at.lng) * r / 2) ** 2;
  return Math.round(12742 * Math.asin(Math.sqrt(Math.min(1, h))) * 1.33 * 10) / 10;
}
export const pays = (a: Asked) => a.price ?? a.offer ?? a.suggest;
/** What one driven kilometre brings, the empty way to the pick up counted too. An own-way drop has no empty way. */
export const perKm = (a: Asked, at: Pt | null) => pays(a) / Math.max(1, a.km + (a.tripId ? 0 : awayKm(at, a.fromAt) ?? 0));
export type Only = 'all' | 'town' | 'far' | Service;
export const matches = (a: Asked, only: Only) => only === 'all' || (only === 'town' ? !a.far : only === 'far' ? a.far : a.service === only);
/** Best first: on my own way, then what a driven kilometre brings, then the one that ends first. Ended ones are gone. */
export const best = (l: Asked[], at: Pt | null, now: number, only: Only = 'all') => l.filter(a => a.until > now && a.answer === 'rang' && matches(a, only)).sort((a, b) => Number(!!b.tripId) - Number(!!a.tripId) || perKm(b, at) - perKm(a, at) || a.until - b.until);
/** Only the choices that change something: a filter with everything or nothing in it isn't shown. */
export const filters = (l: Asked[]): Only[] => { const f = (['town', 'far', 'bike', 'auto', 'car', 'way', 'parcel'] as Only[]).filter(o => { const n = l.filter(a => matches(a, o)).length; return n > 0 && n < l.length; }); return f.length ? ['all', ...f] : []; };
/** Where the pick up stands on the bar from me to the drop, 12 to 60 of 100, so that all three names fit. */
export const pickAt = (away: number | null, km: number) => Math.round(Math.min(60, Math.max(12, ((away ?? 0) / Math.max(1, (away ?? 0) + km)) * 100)));
export const left = (until: number, now: number) => { const s = Math.max(0, Math.ceil((until - now) / 1000)); return s < 3600 ? `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}` : `${Math.floor(s / 3600)} h`; };
/** A step up or down in whole rupees; never outside what is allowed here. */
export const stepPrice = (p: number, by: number, least: number, most: number) => Math.min(most, Math.max(least, p + by));
export const priceStep = (p: number) => (p >= 100_000 ? 5000 : p >= 20_000 ? 1000 : 500);
export const NEXT: Partial<Record<string, 'here' | 'riding' | 'done'>> = { booked: 'here', here: 'riding', riding: 'done' };
/** The admin's rule travels with the order; without it: a code at the start, and at the door of a parcel. */
export const codeFor = (o: Pick<Order, 'state' | 'service' | 'needs'>) => (o.state === 'here' && (o.needs?.start ?? true) ? 'start' : o.state === 'riding' && (o.needs?.end ?? o.service === 'parcel') ? 'end' : null);
export const photoFor = (o: Pick<Order, 'state' | 'service'>) => o.service === 'parcel' && (o.state === 'here' || o.state === 'riding');
/** The fare, our fee once, what stays. Null while the fee isn't known yet: never shown as zero. */
export const stays = (price: number | null, fee: number | null | undefined) => (price == null || fee == null ? null : price - fee);
export const KIND = (t: T): Record<Car['kind'], string> => ({ bike: t('app.lift.d.bike', 'Bike or scooter'), auto: t('app.lift.d.auto', 'Auto'), car: t('app.lift.d.car', 'Car') });
export const CAR_STATE = (t: T): Record<Car['state'], string> => ({ draft: t('app.lift.d.v_draft', 'Not sent yet'), waiting: t('app.lift.d.v_waiting', 'Being checked'), open: t('app.lift.d.v_open', 'Checked'), refused: t('app.lift.d.v_refused', 'Needs a change'), paused: t('app.lift.d.v_paused', 'Paused by LoopVib') });
export const MISSING = (t: T): Record<string, string> => ({ name: t('app.lift.d.m_name', 'the name'), colour: t('app.lift.d.m_colour', 'the colour'), plate: t('app.lift.d.m_plate', 'the number plate'), photos: t('app.lift.d.m_photos', 'the photos'), works: t('app.lift.d.m_works', 'what you want to do'), helmets: t('app.lift.d.m_helmets', 'two helmets') });
export const plateOk = (s: string) => /^([A-Z]{2}\d{1,2}[A-Z]{0,3}\d{3,4}|\d{2}BH\d{4}[A-Z]{1,2})$/.test(s.toUpperCase().replace(/[^A-Z0-9]/g, ''));
export const rupeesToPaise = (s: string): number | null => (/^\d{1,4}(\.\d{1,2})?$/.test(s.trim()) ? Math.round(Number(s) * 100) : null);
/** Half past the next half hour, so there is time for somebody to ask. */
export const leaveFirst = (now: number) => Math.ceil((now + 1_800_000) / 1_800_000) * 1_800_000;
