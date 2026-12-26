// What the server says about the photos of a post (post.pictures by media id): measured words for people who don't see it (pictureWords), and whether its file says it was edited (editedSigns). Both OFF. Pure (test/engines26p.test.ts).
import type { Seen } from './describeLine';
export type Sign = 'tool' | 'made' | 'mark';
export type PicFact = { seen?: Seen; edited?: Sign[]; asked?: boolean };
type Item = { url?: string | null; alt?: string | null; kind?: string };
export const midOf = (url: unknown) => String(url ?? '').split('/').pop()!.split('?')[0].split('.')[0];
/** The photos of a post in order, each with its own words and what is known about it. */
export const photosOf = (p: { media?: Item[] | null; mediaUrl?: string | null; mediaKind?: string | null; pictures?: Record<string, PicFact> | null }): { id: string; alt: string; fact: PicFact | null }[] => (p.media?.length ? p.media : p.mediaUrl && p.mediaKind !== 'video' ? [{ url: p.mediaUrl }] : []).filter(m => m?.url && m.kind !== 'video').map(m => { const id = midOf(m.url); return { id, alt: String(m.alt ?? '').trim(), fact: p.pictures?.[id] ?? null }; });
/** Every sign once, the plainest first. */
export const signsOf = (p: Parameters<typeof photosOf>[0]): Sign[] => (['made', 'mark', 'tool'] as const).filter(s => photosOf(p).some(x => x.fact?.edited?.includes(s)));
let say: ((s: Seen) => string) | null = null;
/** Mounted once: how a sentence is made in the person's language (engines/PictureWords.tsx). */
export const setSay = (f: typeof say) => { say = f; };
/** The words for a photo that has none of its own. */
export const wordsFor = (fact: PicFact | null | undefined): string => (fact?.seen && say ? say(fact.seen) : '');
export const factOf = (p: { pictures?: Record<string, PicFact> | null }, url: unknown): PicFact | null => p.pictures?.[midOf(url)] ?? null;
