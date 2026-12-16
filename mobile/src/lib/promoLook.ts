// Which look an own promotion is drawn in, and its frames (admin promotions, owner 15 Dec). Pure, so node:test covers it.
export type Cta = { label?: string | null; url?: string | null; deepLink?: string | null } | null | undefined;
export type PromoFrame = { url: string; kind: 'image' | 'video'; title?: string; text?: string; alt?: string; ctaLabel?: string; ctaUrl?: string | null };
/** Places added on 15 Dec. They ask the server only while an admin has them on; the old places ask as before. */
export const NEW_PLACES = ['search', 'notifications', 'header', 'bottombar', 'raji', 'webapp', 'signin', 'profile', 'business'] as const;
export const STRIPS: readonly string[] = ['header', 'bottombar', 'webapp'];      // one slim line, never a tall card
export const placeOn = (promotions: any, surface: string): boolean => !(NEW_PLACES as readonly string[]).includes(surface) || (Array.isArray(promotions?.places) && promotions.places.includes(surface));
export const fullUrl = (u: string, api: string) => (u.startsWith('/') ? api + u : u);
const good = (f: any): f is PromoFrame => !!f && typeof f.url === 'string' && /^(https:\/\/|\/media\/)/.test(f.url) && (f.kind === 'image' || f.kind === 'video');
export const framesOf = (x: any): PromoFrame[] => (Array.isArray(x?.frames) ? x.frames.filter(good).slice(0, 10) : []);
/** story and carousel need two frames; short video and Drift need a video; a flash card needs a picture or video. Anything else is the plain card, so an older or odd answer still shows. */
export type Look = 'card' | 'story' | 'carousel' | 'tall' | 'blink';
export function lookOf(format: string | undefined, media: { url: string; kind: string } | null | undefined, frames: PromoFrame[]): { look: Look; frames: PromoFrame[] } {
  if ((format === 'story' || format === 'carousel') && frames.length >= 2) return { look: format, frames };
  const own = good(media) ? [media] : [];
  if (format === 'shorts' || format === 'drift') { const v = [...own, ...frames].find(f => f.kind === 'video'); if (v) return { look: 'tall', frames: [v] }; }
  if (format === 'blink' && own.length) return { look: 'blink', frames: own };
  return { look: 'card', frames: [] };
}
/** A frame's own button, else the promotion's, else its product's store page for this phone. */
export function linkOf(f: PromoFrame | undefined, cta: Cta, product: Record<string, string> | undefined, platform: string): { label: string | null; to: string } | null {
  if (f?.ctaUrl) return { label: f.ctaLabel || null, to: f.ctaUrl };
  const c = cta?.deepLink || cta?.url; if (c) return { label: cta?.label || null, to: c };
  const p = product?.[platform] || product?.web; return p && /^https:\/\//.test(p) ? { label: cta?.label || null, to: p } : null;
}
/** Subtitles as the video player's own timed captions; a line stays until the next one, six seconds at most. Nothing when there are none. */
export const subsEdit = (x: any): { trimStart: number; trimEnd: number; speed: number; captions: { text: string; align: 'center'; at: number; style: 'clean'; until: number }[] } | undefined => {
  const l = (Array.isArray(x) ? x : []).filter((c: any) => c && typeof c.text === 'string' && c.text && typeof c.at === 'number' && c.at >= 0).slice(0, 60);
  return l.length ? { trimStart: 0, trimEnd: 0, speed: 1, captions: l.map((c: any, i: number) => ({ text: c.text, align: 'center' as const, at: c.at, style: 'clean' as const, until: Math.min(l[i + 1]?.at ?? Infinity, c.at + 6) })) } : undefined; };
/** Phone, tablet or computer, from the window only (an admin may show a promotion on one kind). */
export const screenKind = (os: string, short: number, width: number): 'phone' | 'tablet' | 'desktop' => (os === 'web' && width >= 1024 ? 'desktop' : short >= 600 ? 'tablet' : 'phone');
