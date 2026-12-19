// Sending a parcel: the rules of the screens, no phone (test/shopParcels.test.ts). The server has the same rules and the last word (shop_parcels.py).
export type Spot = { name: string; phone: string; address: string; pin: string };
export type Size = 'letter' | 'small' | 'medium' | 'large';
export type Ask = { from: Spot; to: Spot; size: Size; grams: number; fragile: boolean; what: string; storeId?: string };
export type Way = { id: string; name: string; free: number | null; km: number | null; days: [number, number] | null; pricePaise: number | null; ready: boolean; why: string | null };
export type Carry = { ready: boolean; why: string | null; pricePaise: number | null };
export type Parcel = { id: string; at: number; state: string; way: string; name: string; courier: boolean; size: Size; grams: number; fragile: boolean; what: string; from: Spot | null; to: Spot | null; counter: string | null; pricePaise: number | null; number: string | null; page: string | null;
  sentAt: number | null; days: [number, number] | null; steps: { to: string; at: number }[]; job: { state: string } | null; canCancel: boolean; canSend: boolean; canGot: boolean; canAgain: boolean;
  valuePaise?: number | null; pickCode?: string | null; proof?: { stage: 'pick' | 'drop'; at: number; takenBy: string | null }[]; tries?: number; canAgain2?: boolean; claim?: { what: string; state: string; paise?: number | null; answer?: string } | null };
export const SIZES: [Size, string][] = [['letter', 'Letter'], ['small', 'Small'], ['medium', 'Medium'], ['large', 'Large']];
export const STATE: Record<string, string> = { booked: 'Booked', way: 'On the way', counter: 'At their counter', sent: 'Sent', got: 'It arrived', back: 'It came back to you', cancelled: 'Cancelled' };
export const isCourier = (id: string) => id !== 'own' && id !== 'driver';

/** "800", "800 g", "1.5 kg" in grams; null when it isn't a weight. A bare number is grams. */
export function grams(t: string): number | null {
  const m = t.trim().toLowerCase().replace(',', '.').match(/^(\d+(?:\.\d+)?)\s*(kg|g)?$/); if (!m) return null;
  const n = Math.round(+m[1] * (m[2] === 'kg' ? 1000 : 1)); return n >= 1 && n <= 10_000_000 ? n : null;
}
export const weight = (g: number) => (g >= 1000 ? `${+(g / 1000).toFixed(2)} kg` : `${g} g`);
export const pinOk = (p: string) => /^[1-9]\d{5}$/.test(p.trim());
/** The first thing that is missing, or null. */
export function missing(a: { from: Spot; to: Spot; what: string; weight: string }): 'from' | 'to' | 'weight' | 'what' | null {
  const ok = (s: Spot) => s.name.trim().length > 1 && s.address.trim().length > 4 && s.phone.replace(/\D/g, '').length >= 10 && pinOk(s.pin);
  return !ok(a.from) ? 'from' : !ok(a.to) ? 'to' : grams(a.weight) == null ? 'weight' : !a.what.trim() ? 'what' : null;
}
/** 12 to 32 small letters and digits: the same for every tap of one booking, so it is booked once. */
export const newKey = (rnd: () => number = Math.random, now: number = Date.now()) => `${now.toString(36)}${Array.from({ length: 10 }, () => Math.floor(rnd() * 36).toString(36)).join('')}`.slice(0, 32);
