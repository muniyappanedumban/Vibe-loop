/** Vehicles rental shops add themselves (server shop_vehicles.py, switch shopVehicles, OFF): the form's rules and the words, apart from the screens. */
import { paiseOf } from './chatToolRules';
import { rupeesOf } from './bizShopRules';

export type Vehicle = { id: string; name: string; wheels: number; fuel: string; seats: number; dayPaise: number; hourPaise: number | null; depositPaise: number; helmets: boolean; driver: boolean; picture: string | null; area: string; lat: number; lng: number };
export type Mine = Vehicle & { licence: string; paused: boolean; state: 'new' | 'ok' | 'refused'; reason: string };
export type ForRent = Vehicle & { km: number; shop: { id: string; name: string; message: boolean } };
export type Form = { id?: string; name: string; wheels: number; fuel: string; seats: string; day: string; hour: string; deposit: string; helmets: boolean; driver: boolean; picture: string | null; licence: string; area: string; lat: number | null; lng: number | null };
export const EMPTY: Form = { name: '', wheels: 2, fuel: 'petrol', seats: '2', day: '', hour: '', deposit: '', helmets: false, driver: false, picture: null, licence: '', area: '', lat: null, lng: null };
export const WHEELS = [2, 3, 4], FUELS = ['petrol', 'diesel', 'electric', 'cng'];

const money = (s: string) => (s.trim() ? paiseOf(s) : 0);
/** What still has to be filled in; null = ready to send. */
export function missing(f: Form): 'name' | 'seats' | 'day' | 'hour' | 'deposit' | 'licence' | 'area' | 'place' | null {
  if (f.name.trim().length < 2) return 'name';
  const seats = Number(f.seats); if (!Number.isInteger(seats) || seats < 1 || seats > 20) return 'seats';
  if (!money(f.day)) return 'day';
  if (f.hour.trim() && !money(f.hour)) return 'hour';
  if (f.deposit.trim() && money(f.deposit) === null) return 'deposit';
  if (f.licence.trim().length < 5) return 'licence';
  if (f.area.trim().length < 3) return 'area';
  return f.lat === null || f.lng === null ? 'place' : null;
}
export const bodyOf = (f: Form) => ({ name: f.name.trim(), wheels: f.wheels, fuel: f.fuel, seats: Number(f.seats), dayPaise: money(f.day)!, hourPaise: f.hour.trim() ? money(f.hour) : null, depositPaise: money(f.deposit) ?? 0,
  helmets: f.helmets, driver: f.driver, picture: f.picture, licence: f.licence.trim(), area: f.area.trim(), lat: f.lat!, lng: f.lng! });
const back = (p: number | null) => (p ? String(p / 100) : '');
export const formOf = (v: Mine): Form => ({ id: v.id, name: v.name, wheels: v.wheels, fuel: v.fuel, seats: String(v.seats), day: back(v.dayPaise), hour: back(v.hourPaise), deposit: back(v.depositPaise), helmets: v.helmets, driver: v.driver, picture: v.picture, licence: v.licence, area: v.area, lat: v.lat, lng: v.lng });
/** The next vehicle of the same shop starts with the shop's licence and place. */
export const nextForm = (list: Mine[]): Form => (list[0] ? { ...EMPTY, licence: list[0].licence, area: list[0].area, lat: list[0].lat, lng: list[0].lng } : EMPTY);

type Tr = (k: string, en: string) => string; const K = 'app.lib.shopVehicles.';
export const wheelWord = (n: number, t: Tr) => (n === 2 ? t(K + 'w2', 'Two wheeler') : n === 3 ? t(K + 'w3', 'Three wheeler') : t(K + 'w4', 'Four wheeler'));
export const fuelWord = (f: string, t: Tr) => ({ petrol: t(K + 'petrol', 'Petrol'), diesel: t(K + 'diesel', 'Diesel'), electric: t(K + 'electric', 'Electric'), cng: t(K + 'cng', 'CNG') } as Record<string, string>)[f] ?? f;
export const rentLine = (v: Vehicle, t: Tr) => [`${rupeesOf(v.dayPaise)} ${t(K + 'a_day', 'a day')}`, v.hourPaise ? `${rupeesOf(v.hourPaise)} ${t(K + 'an_hour', 'an hour')}` : null, v.depositPaise ? `${t(K + 'deposit', 'deposit')} ${rupeesOf(v.depositPaise)}` : null].filter(Boolean).join(' · ');
export const kindLine = (v: Vehicle, t: Tr) => [wheelWord(v.wheels, t), fuelWord(v.fuel, t), `${v.seats} ${t(K + 'seats', 'seats')}`, v.helmets ? t(K + 'helmets', 'helmet given') : null, v.driver ? t(K + 'driver', 'with driver') : null].filter(Boolean).join(' · ');
export const rentalsUrl = (at: { lat: number; lng: number }, f: { wheels?: number; fuel?: string }) => `/travel/rentals?lat=${at.lat.toFixed(3)}&lng=${at.lng.toFixed(3)}&km=50${f.wheels ? `&wheels=${f.wheels}` : ''}${f.fuel ? `&fuel=${f.fuel}` : ''}`;
