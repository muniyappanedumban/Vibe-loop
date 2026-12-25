// Ads Manager app: how one ad looks in the feed, a story and a reel (features.adsPhonePreview, OFF), the same choice of words and picture as the
// website's full-screen preview (web/src/extra.tsx Preview) and the app's Business preview. Pure: no network, no React.
export type Part = { title?: string; body?: string; cta?: string; url?: string; format?: string; status?: string; media?: { url?: string; view?: string; kind?: string }[] };
export type Look = { brand: string; title: string; body: string; cta: string; url: string; picture: string; chat: boolean; post: boolean };
export type Gap = 'picture' | 'headline' | 'link';
export const SIZES: [key: 'feed' | 'story' | 'reel', ratio: number][] = [['feed', 4 / 5], ['story', 9 / 16], ['reel', 9 / 16]];
const str = (v: unknown) => (typeof v === 'string' ? v.trim() : '');

/** The campaign's own words and picture; an ad whose words and picture are in one of its parts shows that part (not one that was turned down). */
export function adLook(c: { name?: string; type?: string; creative?: Record<string, unknown> | null }, parts: Part[] = []): Look {
  const own = (c.creative ?? {}) as Record<string, any>;
  const part = str(own.title) || str(own.mediaUrl) || own.media?.[0]?.url || str(own.image) ? null : parts.find(p => ['image', 'text', 'click_to_chat'].includes(p.format ?? '') && p.status !== 'rejected') ?? null;
  const pic = part?.media?.find(m => m?.kind !== 'video');
  return { brand: str(own.brand) || str(c.name), title: str(part ? part.title : own.title ?? own.headline), body: str(part ? part.body : own.body), cta: str(part ? part.cta : own.cta),
    url: str(part ? part.url : own.url), picture: part ? str(pic?.view ?? pic?.url) : str(own.mediaUrl) || str(own.media?.[0]?.url) || str(own.image), chat: part?.format === 'click_to_chat', post: c.type === 'sponsored_post' };
}

/** What is still missing. A sponsored post is shown as it is, so nothing is asked of it; an ad that opens a chat needs no link. */
export const adGaps = (l: Look): Gap[] => l.post ? [] : [...(l.picture ? [] : ['picture' as const]), ...(l.title ? [] : ['headline' as const]), ...(l.url || l.chat ? [] : ['link' as const])];
