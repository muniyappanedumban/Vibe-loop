/** Where somebody is, as it leaves this phone. The server keeps one position and rounds it for each person who may see it, so it is exact only while somebody was given the precise
 *  place; else the coarse one leaves (two decimals, about 1.1 km). Without any share nothing is sent. An unreadable precision counts as approximate. */
export type Pos = { lat: number; lng: number };
const round = (v: number) => Math.round(v * 100) / 100;
export const coarse = (p: Pos): Pos => ({ lat: round(p.lat), lng: round(p.lng) });
/** features.friendMapAreas (OFF): the middle of the square of about 1.1 x m that holds the place, the same as the server's snap() (routes_orbit.py). Doing it twice changes nothing. */
export const areaOf = (p: Pos, m: number): Pos => { const r6 = (v: number) => Math.round(v * 1e6) / 1e6, k = (m * 1.1) / 111_320, lat = r6(Math.round(p.lat / k) * k), q = k / Math.max(0.05, Math.cos((lat * Math.PI) / 180)); return { lat: Math.max(-90, Math.min(90, lat)), lng: Math.max(-180, Math.min(180, r6(Math.round(p.lng / q) * q))) }; };
export const outgoing = (p: Pos, running: { precision?: unknown; area?: number }[]): Pos | null => {
  if (!running.length || ![p.lat, p.lng].every(Number.isFinite)) return null;
  if (running.some(s => s.precision === 'precise')) return { lat: p.lat, lng: p.lng };
  const areas = running.map(s => s.area).filter((m): m is number => typeof m === 'number' && m >= 100); return areas.length ? areaOf(p, Math.min(...areas)) : coarse(p);
};
