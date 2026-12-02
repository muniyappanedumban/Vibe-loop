// vlq #346 radius ads (restacked from task/reach-web-dendo-80 for vibeloop5; server 39a84bc1, OFF by default, owner YES 1 Dec).
// A coarse point (2 decimals, about 1 km) is added to /ads/slot ONLY when:
//  - location permission was ALREADY granted for another feature (this never asks for it),
//  - the place is a Glow place (never in Hush),
//  - and a last known position exists (no fresh fix is requested).
// The point is never stored: kept in memory for 10 minutes so the phone isn't asked on every ad. No point = no radius ads.
import { onLeave } from './accountScope';
export const coarse = (lat: number, lng: number) => `&lat=${lat.toFixed(2)}&lng=${lng.toFixed(2)}`;
let cache: { q: string; at: number } | null = null;
export const forgetAdArea = () => { cache = null; };
onLeave(forgetAdArea);   // an account switch or sign-out drops the remembered point
export async function adAreaQuery(place: string, os: string, L: any = null): Promise<string> {
  if (os === 'web' || place.startsWith('hush_')) return '';
  if (cache && Date.now() - cache.at < 10 * 60_000) return cache.q;
  let q = '';
  try {
    const loc = L ?? require('expo-location');
    const p = await loc.getForegroundPermissionsAsync();          // asks nothing: only reads what was granted before
    if (p?.granted) { const pos = await loc.getLastKnownPositionAsync({ maxAge: 30 * 60_000 }); if (pos) q = coarse(pos.coords.latitude, pos.coords.longitude); }
  } catch {}
  cache = { q, at: Date.now() }; return q;
}
