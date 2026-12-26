// The day arc (features.dayArc, OFF): the last 24 hours as the ring of our logo, the yellow dot is the sun. Every story stands at the hour when it was really posted.
// No phone and no network here (test/look27.test.ts).
export const DAY = 86_400_000;
export type OnArc<X> = { x: X; at: number; /** where it stands, 0 = a day ago, 1 = now */ f: number };
const hold = (v: number) => Math.max(0, Math.min(1, v));
/** People in the order of their hour, pushed apart so that no two faces cover each other; the hour that is said stays the true one. The newest `most` people come, `left` says how many do not fit. */
export function arcOf<X extends { at: number }>(list: X[], now: number, most: number): { on: OnArc<X>[]; left: number } {
  const fit = Math.max(1, Math.min(12, Math.round(most))), all = list.filter(x => x.at > now - DAY && x.at <= now + 60_000).sort((a, b) => a.at - b.at), on = all.slice(-fit).map(x => ({ x, at: x.at, f: hold(1 - (now - x.at) / DAY) }));
  const gap = on.length > 1 ? Math.min(0.125, 1 / (on.length - 1)) : 0;
  for (let i = 1; i < on.length; i++) on[i]!.f = Math.max(on[i]!.f, on[i - 1]!.f + gap);
  if (on.length && on[on.length - 1]!.f > 1) { on[on.length - 1]!.f = 1; for (let i = on.length - 2; i >= 0; i--) on[i]!.f = Math.min(on[i]!.f, on[i + 1]!.f - gap); }
  for (const o of on) o.f = hold(o.f);
  return { on, left: list.length - on.length };
}
/** A place on the half ring, in parts of the card's width and height. */
export const spot = (f: number): [number, number] => { const a = Math.PI * (1 - hold(f)); return [0.5 + 0.41 * Math.cos(a), 0.66 - 0.5 * Math.sin(a)]; };
/** Where a finger points on the ring (x and y in parts of the card). */
export const pull = (x: number, y: number): number => hold(1 - Math.atan2(Math.max(0, 0.66 - y) / 0.5, (x - 0.5) / 0.41) / Math.PI);
export const near = (on: { f: number }[], f: number): number => on.reduce((b, o, i) => (Math.abs(o.f - f) < Math.abs(on[b]!.f - f) ? i : b), 0);
const SKIES: [number, [string, string, string]][] = [[1, ['#0a1140', '#1d2c86', '#3a2a8f']], [6, ['#c2512a', '#a8683a', '#4a6fc0']], [9, ['#1f66cc', '#2f7ccf', '#4a86b8']], [13, ['#1554c9', '#2470c4', '#3f7fae']], [17, ['#b84a1e', '#b0602a', '#6f43ab']], [19, ['#96305c', '#a8503a', '#3a1f7a']], [22, ['#0a1140', '#1d2c86', '#3a2a8f']]];
/** The sky of an hour, dark enough at every hour for white words. */
export const skyOf = (hour: number): [string, string, string] => { const far = (a: number) => { const d = Math.abs(a - hour) % 24; return Math.min(d, 24 - d); }; return SKIES.reduce((a, b) => (far(b[0]) < far(a[0]) ? b : a))[1]; };
