// R71 #40 "What to read next": the guide after the current one in its section's own order (admin sets the order),
// wrapping to the first; none when the section has only this one. Rules first; a learned order can replace it later. No imports.
export type GuideItem = { slug: string; title: string; summary?: string; minutes?: number };
export function readNext(items: GuideItem[], current: string): GuideItem | null {
  const xs = items.filter(i => i && typeof i.slug === 'string'); const k = xs.findIndex(i => i.slug === current);
  if (xs.length < 2) return null;
  const n = xs[(k + 1) % xs.length]; return n.slug === current ? null : n;
}
