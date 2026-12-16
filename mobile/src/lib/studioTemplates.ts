// Ready-made films: the small sums of the page (tested). The film itself is put together by the server (studio_templates.py).
export type Spot = { key: string; when: 'start' | 'end' | 'all' | 'first' | 'last'; x: number; y: number; scale: number; color: string };
export type Card = { id: string; name: string; use: string; shape: string; least: number; most: number; sec: number; asks: { key: string; label: string; hint: string }[]; texts: Spot[] };
export type Put = { url: string; name: string; kind: 'video' | 'image'; dur: number };
/** How many clips are still missing. */
export const enough = (t: Pick<Card, 'least'>, n: number) => Math.max(0, t.least - n);
/** The words of the first picture, never two on one height. */
export function places(t: Card): (Spot & { label: string })[] {
  const out: (Spot & { label: string })[] = [];
  for (const s of [...t.texts].sort((a, b) => Number(a.when === 'end' || a.when === 'last') - Number(b.when === 'end' || b.when === 'last'))) if (!out.some(o => Math.abs(o.y - s.y) < 0.1 || o.key === s.key)) out.push({ ...s, label: t.asks.find(a => a.key === s.key)?.label ?? '' });
  return out;
}
export const move = <T,>(xs: T[], i: number): T[] => (i < 1 || i >= xs.length ? xs : [...xs.slice(0, i - 1), xs[i], xs[i - 1], ...xs.slice(i + 1)]);
