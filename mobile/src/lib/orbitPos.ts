/** Where somebody is, as it leaves this phone. The server keeps ONE position for all running shares, so it may be exact only when EVERY one of them is precise by the
 *  person's choice; one approximate share is enough for the coarse one (two decimals, about 1.1 km), and whoever was promised the precise place gets the coarse one too: the
 *  screen says so. Without any share nothing is sent. An unreadable precision counts as approximate. */
export type Pos = { lat: number; lng: number };
const round = (v: number) => Math.round(v * 100) / 100;
export const coarse = (p: Pos): Pos => ({ lat: round(p.lat), lng: round(p.lng) });
export const allPrecise = (running: { precision?: unknown }[]): boolean => running.length > 0 && running.every(s => s.precision === 'precise');
export const outgoing = (p: Pos, running: { precision?: unknown }[]): Pos | null => {
  if (!running.length || ![p.lat, p.lng].every(Number.isFinite)) return null;
  return allPrecise(running) ? { lat: p.lat, lng: p.lng } : coarse(p);
};
export const mixed = (running: { precision?: unknown }[]): boolean => running.some(s => s.precision === 'precise') && !allPrecise(running);
