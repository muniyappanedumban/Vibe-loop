// Pure part of adDoing.tsx (test/adDoing.test.ts). A number the server leaves out (null) means too few people: it is said, never shown as 0.
export type Health = { score: number; fixes: { key: string; text: string }[] };
export type Funnel = { steps: { step: string; people: number | null }[]; note: string };
export type Seen = { byTimesSeen: { seen: string; people: number | null; tapRate: number | null }[]; advice: string | null };
export type Places = { places: { placement: string; impressions: number | null; clicks: number | null; ctr: number | null }[]; keep: string[]; note: string };
export type Target = { costPerResult: number | null; resultIs: string; target: number | null; note: string };
export type Visits = { clicked: number | null; ordered: number | null; stores: number; days: number };
export type PartKey = 'health' | 'funnel' | 'seen' | 'places' | 'target' | 'visits' | 'link';
/** Part, its switch and its address. A part is asked for only while its switch is on. */
export const PARTS: [PartKey, string, string][] = [['health', 'adHealth', 'health'], ['funnel', 'mkFunnel', 'funnel'], ['seen', 'mkFatigue', 'fatigue'], ['places', 'mkAutoPlaces', 'auto-places'], ['target', 'mkOptimise', 'optimise'], ['visits', 'footfallAds', 'footfall'], ['link', 'mkAttribution', 'lift']];
export const partsOn = (f: Record<string, unknown> | null | undefined) => PARTS.filter(p => f?.[p[1]] === true);
export const FEW = 'fewer than 50';
export const people = (n: number | null) => n == null ? FEW : n.toLocaleString('en-IN');
export const scoreWord = (n: number) => n >= 80 ? 'Good' : n >= 50 ? 'Can be better' : 'Needs your help';
/** Of the people of the step before, how many went on. Nothing where a count is missing. */
export const wentOn = (s: Funnel['steps'], i: number) => { const a = i ? s[i - 1].people : null, b = s[i].people; return a && b != null ? `${Math.min(100, Math.round(b * 100 / a))}% went on` : undefined; };
export const placeLine = (p: Places['places'][number]) => p.impressions == null ? 'not enough views yet' : `${p.impressions.toLocaleString('en-IN')} views, ${p.ctr == null ? 0 : p.ctr}% tapped`;
export const dropped = (p: Places) => p.places.map(x => x.placement).filter(x => !p.keep.includes(x));
export const paiseOf = (s: string) => { const n = Math.round(Number(s) * 100); return s.trim() && n >= 100 ? n : null; };
