// Reads the server's answer strictly: no title or label, or a link that isn't https, is not drawn.
export type WebPromoItem = { label: string; title: string; text: string; note: string; image: string | null; cta: { label: string; url: string } | null };
const str = (v: unknown): string => (typeof v === 'string' ? v.trim() : '');
/** Every banner that is on, in the order staff gave. An older server sends one. */
export function promosOf(d: unknown, api: string): WebPromoItem[] { const xs = (d as { items?: unknown } | null)?.items; return (Array.isArray(xs) ? xs.map(item => promoOf({ item }, api)) : [promoOf(d, api)]).filter((x): x is WebPromoItem => !!x); }
export function promoOf(d: unknown, api: string): WebPromoItem | null {
  const i = (d as { item?: Record<string, unknown> | null } | null)?.item; if (!i || !str(i.title) || !str(i.label)) return null;
  const c = i.cta as Record<string, unknown> | null | undefined; const m = i.media as Record<string, unknown> | null | undefined; const u = m?.kind === 'image' ? str(m.url) : '';
  return { label: str(i.label), title: str(i.title), text: str(i.text), note: str(i.note), image: u.startsWith('/media/') ? api + u : /^https:\/\//.test(u) ? u : null,
    cta: c && str(c.label) && /^https:\/\//.test(str(c.url)) ? { label: str(c.label), url: str(c.url) } : null };
}
