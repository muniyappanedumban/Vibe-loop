// Where the phone is, for one answer of RAJI. Only when the person allowed the place already: no question pops up in the middle of a talk. null = not known, RAJI asks.
import { placeNow } from './placeNow';
export async function hereFor(): Promise<{ lat: number; lng: number; name: string } | null> {
  try { const L = require('expo-location'); if (!(await L.getForegroundPermissionsAsync()).granted) return null; const p = await placeNow(L, 5000, 2000); return p && p.lat >= 6 && p.lat <= 38 && p.lng >= 68 && p.lng <= 98 ? { ...p, name: p.name.slice(0, 120) } : null; } catch { return null; }
}
