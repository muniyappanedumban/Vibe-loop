// A parcel with somebody on the way (server: lift_parcels.py): the small decisions, without any screen.
export type Size = { key: string; name: string; note: string; kg: number };
export type ParcelRules = { sizes: Size[]; never: string; ready: boolean };
export type Form = { size: string; kg: string; what: string; to: string; photo: string | null; allowed: boolean };
export const EMPTY: Form = { size: '', kg: '', what: '', to: '', photo: null, allowed: false };
export type Missing = 'size' | 'kg' | 'heavy' | 'what' | 'to' | 'photo' | 'allowed';
export const kgOf = (s: string): number | null => { const n = Number(s.trim().replace(',', '.')); return s.trim() && Number.isFinite(n) && n > 0 ? Math.ceil(n) : null; };      // 2.5 kg counts as 3: the driver is never told less
/** The first thing that is missing, or null when it can be sent. */
export function missing(f: Form, r: ParcelRules): Missing | null {
  const s = r.sizes.find(x => x.key === f.size), kg = kgOf(f.kg);
  return !s ? 'size' : kg === null ? 'kg' : kg > s.kg ? 'heavy' : f.what.trim().length < 2 ? 'what' : f.to.trim().length < 2 ? 'to' : !f.photo ? 'photo' : !f.allowed ? 'allowed' : null;
}
export const parcelOf = (f: Form) => ({ size: f.size, kg: kgOf(f.kg), what: f.what.trim(), to: f.to.trim(), photo: f.photo, allowed: f.allowed });
export type Proof = { size: string; kg: number | null; what: string; to: string; photo: string | null; steps: { to: 'riding' | 'done'; at: number; photo: string | null }[]; needs: null | 'riding' | 'done' };
