/** Live location in a chat (server live_location.py; switch liveLocation, OFF). Only rules here, no phone: test/liveLocation.test.ts. */
export type Share = { id: string; convId: string; until: number; name?: string };      // name: '' = a locked chat
export type Look = { seen?: { name: string; at: number }[]; tells?: boolean; id: string; live: boolean; mine: boolean; until: number; name?: string; at?: number; lat?: number; lng?: number; map?: { url: string; credit?: string } | null; goal?: { name: string; lat: number; lng: number }; metres?: number | null; tell?: boolean };
export const SEND_MS = 20_000, LOOK_MS = 20_000;
export const choices = (longest: number): number[] => [15, 60, 480].filter(m => m <= longest);
/** What still runs: the phone stops by itself at the end, without asking the server. */
export const running = (list: Share[], now: number): Share[] => list.filter(s => s.until > now);
export const minutesLeft = (until: number, now: number): number => Math.max(0, Math.ceil((until - now) / 60_000));
/** Said under the map. A point that is old is called old: the sharer's app may be closed. */
export const ageOf = (at: number, now: number): { kind: 'now' | 'min' | 'old'; n: number } => { const m = Math.floor((now - at) / 60_000); return m < 1 ? { kind: 'now', n: 0 } : { kind: m < 5 ? 'min' : 'old', n: m }; };
export function kmBetween(a: { lat: number; lng: number }, b: { lat: number; lng: number }): number {
  const r = Math.PI / 180, x = Math.sin((b.lat - a.lat) * r / 2), y = Math.sin((b.lng - a.lng) * r / 2);
  return 12742 * Math.asin(Math.min(1, Math.sqrt(x * x + Math.cos(a.lat * r) * Math.cos(b.lat * r) * y * y)));
}
/** "I'm on my way": about how long, from the straight way and a town's speed. Always said as "about". */
export const aboutMin = (metres: number) => Math.max(1, Math.round(metres * 1.3 / 1000 / 22 * 60));
