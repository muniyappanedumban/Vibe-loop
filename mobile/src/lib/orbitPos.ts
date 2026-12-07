/** Where somebody is, as it leaves this phone. The server keeps one position and rounds it for each person who may see it, so it is exact only while somebody was given the precise
 *  place; else the coarse one leaves (two decimals, about 1.1 km). Without any share nothing is sent. An unreadable precision counts as approximate. */
export type Pos = { lat: number; lng: number };
const round = (v: number) => Math.round(v * 100) / 100;
export const coarse = (p: Pos): Pos => ({ lat: round(p.lat), lng: round(p.lng) });
export const outgoing = (p: Pos, running: { precision?: unknown }[]): Pos | null => {
  if (!running.length || ![p.lat, p.lng].every(Number.isFinite)) return null;
  return running.some(s => s.precision === 'precise') ? { lat: p.lat, lng: p.lng } : coarse(p);
};
