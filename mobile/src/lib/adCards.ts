// What a carousel ad shows: its 2 to 10 pictures and videos in the business's order, each with its own line and page (features.adCards, OFF).
export type AdCard = { url: string; video: boolean; title: string; link: string | null };
type Media = { url?: string; kind?: string; headline?: string | null; link?: string | null };
const https = (u?: string | null) => (/^https:\/\/\S+$/i.test(u ?? '') ? u! : null);
/** The cards, or null when this ad isn't a carousel (or has one card left): it then looks as it always did. A card without a page of its own opens the ad's page. */
export function adCards(ad: { url?: string | null; creative?: { format?: string; media?: Media[] | null } | null } | null): AdCard[] | null {
  if (ad?.creative?.format !== 'carousel') return null;
  const out = (ad.creative.media ?? []).filter(m => m.url && (m.kind === 'image' || m.kind === 'video')).slice(0, 10)
    .map(m => ({ url: m.url!, video: m.kind === 'video', title: (m.headline ?? '').trim(), link: https(m.link) ?? https(ad.url) }));
  return out.length > 1 ? out : null;
}
/** Which card is in front after a swipe. `x` is negative in some right-to-left layouts. */
export const cardAt = (x: number, step: number, n: number) => Math.max(0, Math.min(n - 1, Math.round(Math.abs(x) / step)));
