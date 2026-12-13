// Drive alerts (owner 13 Dec 2026; server switch travelDriveAlerts, OFF). Works only while the person keeps the Drive alerts page open:
// the phone's place is read there, compared on the phone with the marked road points around it, and never saved or sent as a trail.
// The points come from open map data, so a road with none marked may still have one. No live traffic, no speed limits from the map.
export type RoadPoint = { id: string; name: string; kind: string; lat: number; lng: number };
export type Fix = { lat: number; lng: number; kmh: number | null };
export const SPEEDS = [40, 60, 80, 100];            // the person's own limit; the map holds none
export const REFETCH_KM = 2, AGAIN_MS = 10 * 60_000;
const RAD = Math.PI / 180;
export const metres = (a: { lat: number; lng: number }, b: { lat: number; lng: number }) => { const dy = (b.lat - a.lat) * 111_320, dx = (b.lng - a.lng) * 111_320 * Math.cos(a.lat * RAD); return Math.sqrt(dx * dx + dy * dy); };
/** How far ahead to tell: about 20 seconds of road, never under 250 m or over 800 m. */
export const reach = (kmh: number | null) => Math.min(800, Math.max(250, Math.round(((kmh ?? 40) / 3.6) * 20)));
export const kmhOf = (mps: number | null | undefined) => mps == null || mps < 0 || !isFinite(mps) ? null : Math.round(mps * 3.6);
/** The nearest marked point inside the reach that was not told in the last ten minutes. */
export function nextAlert(at: Fix, points: RoadPoint[], told: Record<string, number>, now: number): { p: RoadPoint; m: number } | null {
  let best: { p: RoadPoint; m: number } | null = null; const r = reach(at.kmh);
  for (const p of points) { if (now - (told[p.id] ?? 0) < AGAIN_MS) continue; const m = metres(at, p); if (m <= r && (!best || m < best.m)) best = { p, m }; }
  return best;
}
const WORDS: Record<string, string> = { speed_camera: 'Speed camera', speed_breaker: 'Speed breaker', toll: 'Toll gate', check_post: 'Check post', animal_crossing: 'Animal crossing' };
export const alertLine = (p: RoadPoint, m: number) => `${WORDS[p.kind] ?? 'Road alert'} in about ${Math.max(50, Math.round(m / 50) * 50)} metres`;
/** Over the person's own limit by more than 3 km/h (a phone's speed is not exact). */
export const tooFast = (kmh: number | null, limit: number | null) => kmh != null && limit != null && kmh > limit + 3;
export const needPoints = (at: Fix, last: { lat: number; lng: number } | null) => !last || metres(at, last) > REFETCH_KM * 1000;
