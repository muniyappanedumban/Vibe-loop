// Directions by vehicle and the trip cost sum (owner yes 14 Dec 2026; off). The way comes from our own road server; the sum is done on the phone.
import { pinAt, type At } from './cityMap';
import { clockTime, num as fmtNum } from './locale';

export type By = 'walk' | 'two' | 'auto' | 'car' | 'bus';
export const BY: { key: By; name: string }[] = [{ key: 'walk', name: 'Walk' }, { key: 'two', name: 'Two-wheeler' }, { key: 'auto', name: 'Auto' }, { key: 'car', name: 'Car' }, { key: 'bus', name: 'Bus' }];
export type Step = { text: string; turn: 'start' | 'left' | 'right' | 'straight' | 'turnback' | 'circle' | 'ferry' | 'end'; m: number; s: number; at: number; toll: boolean };
export type Way = { km: number; min: number; toll: boolean; ferry: boolean; highway: boolean; line: string; steps: Step[]; stops?: { km: number; min: number }[] };      // stops: each part, when there are places on the way
export type Fuel = 'petrol' | 'diesel' | 'cng' | 'ev';
export type Vehicle = { id: string; kind: Exclude<By, 'walk'>; name: string; fuel: Fuel; per: number; tank: number };
export type Price = Partial<Record<Fuel, number>> & { at?: number };
export type CostInfo = { vehicles: Vehicle[]; price: Price | null; priceFor: string | null; states: { code: string; name: string }[]; directions: boolean };

/** The road server's line: an encoded polyline with 6 decimals. A broken one gives what could be read. */
export function decodeLine(s: string): At[] {
  const out: At[] = []; let i = 0, lat = 0, lng = 0;
  const next = (): number | null => { let r = 0, sh = 0, b: number; do { if (i >= s.length || sh > 30) return null; b = s.charCodeAt(i++) - 63; if (b < 0 || b > 63) return null; r |= (b & 31) << sh; sh += 5; } while (b >= 32); return r & 1 ? ~(r >> 1) : r >> 1; };
  while (i < s.length) { const a = next(), b = next(); if (a == null || b == null) break; lat += a; lng += b; out.push({ lat: lat / 1e6, lng: lng / 1e6 }); }
  return out;
}
/** The line on the map, as the points of an SVG polyline. Points closer than 3 pixels are left out, so a way across India stays light. */
export function linePoints(pts: At[], mid: At, z: number, w: number, h: number): string {
  const out: string[] = []; let x = NaN, y = NaN;
  pts.forEach((p, n) => { const q = pinAt(p, mid, z, w, h); if (n === 0 || n === pts.length - 1 || Math.abs(q.left - x) + Math.abs(q.top - y) >= 3) { x = q.left; y = q.top; out.push(`${x.toFixed(1)},${y.toFixed(1)}`); } });
  return out.join(' ');
}
/** The middle and zoom at which the whole way fits the view. */
export function fitWay(pts: At[], w: number, h: number): { mid: At; z: number } | null {
  if (!pts.length || w <= 0 || h <= 0) return null;
  const la = pts.map(p => p.lat), ln = pts.map(p => p.lng), min = (a: number[]) => a.reduce((x, y) => Math.min(x, y)), max = (a: number[]) => a.reduce((x, y) => Math.max(x, y));
  const a = { lat: min(la), lng: min(ln) }, b = { lat: max(la), lng: max(ln) }, mid = { lat: (a.lat + b.lat) / 2, lng: (a.lng + b.lng) / 2 };
  for (let z = 17; z > 4; z--) { const p = pinAt(a, mid, z, w, h), q = pinAt(b, mid, z, w, h); if (Math.abs(q.left - p.left) <= w * 0.82 && Math.abs(q.top - p.top) <= h * 0.78) return { mid, z }; }
  return { mid, z: 4 };
}
export const metres = (m: number) => (m < 950 ? `${Math.max(10, Math.round(m / 10) * 10)} m` : `${(m / 1000).toFixed(1)} km`);
export const minutes = (n: number) => (n < 60 ? `${n} min` : `${Math.floor(n / 60)} h${n % 60 ? ` ${n % 60} min` : ''}`);
export const reachAt = (min: number, now: Date) => clockTime(new Date(now.getTime() + min * 60_000));

export const FUEL_WORDS: Record<Fuel, { name: string; unit: string; per: string; price: string }> = {
  petrol: { name: 'Petrol', unit: 'litres', per: 'km per litre', price: '₹ a litre' }, diesel: { name: 'Diesel', unit: 'litres', per: 'km per litre', price: '₹ a litre' },
  cng: { name: 'CNG', unit: 'kg', per: 'km per kg', price: '₹ a kg' }, ev: { name: 'Charge', unit: 'units', per: 'km per unit', price: '₹ a unit' } };
export type CostIn = { km: number; per: number; price: number; toll: number; people: number; left: number | null; back: boolean };
export type CostOut = { km: number; need: number; fuel: number; toll: number; total: number; each: number; range: number | null; enough: boolean | null };
/** Null until the distance, the mileage and the price are known: a half sum would look like an answer. */
export function costOf(c: CostIn): CostOut | null {
  const ok = [c.km, c.per, c.price].every(n => Number.isFinite(n) && n > 0); if (!ok) return null;
  const x = c.back ? 2 : 1, km = c.km * x, need = km / c.per, fuel = need * c.price, toll = Math.max(0, c.toll || 0) * x, total = fuel + toll, range = c.left != null && c.left >= 0 ? c.left * c.per : null;
  return { km, need, fuel, toll, total, each: total / Math.max(1, Math.floor(c.people || 1)), range, enough: range == null ? null : range >= km };
}
/** Two- and three-wheelers normally pay no toll on national highways, so the box starts at 0 for them. */
export const tollFree = (kind: By) => kind === 'walk' || kind === 'two' || kind === 'auto';
export const num = (s: string) => { const n = Number(s.replace(/,/g, '.').trim()); return s.trim() && Number.isFinite(n) ? n : NaN; };
export const rupees = (n: number) => `₹${fmtNum(Math.round(n))}`;
/** A price is old after 30 days; the day is always shown. */
export const priceOld = (at: number | undefined, now: number) => at != null && now - at > 30 * 86_400_000;
