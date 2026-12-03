// What an ad's button does. "Call now" (features.adCallButton, OFF): the server sends the business's own reviewed number, and only to adults.
type Ad = { cta?: string | null; url?: string | null; creative?: { phone?: string | null } | null };
export type AdButton = { title: string; url: string; phone?: string };
/** Digits only, or nothing: a number with codes like * or # could do something other than call. */
const dial = (n?: string | null) => { const d = (n ?? '').replace(/[\s().-]/g, ''); return /^\+?\d{7,15}$/.test(d) ? d : null; };
export function adButton(ad: Ad | null, calls: boolean): AdButton | null {
  if (!ad) return null;
  const to = calls ? dial(ad.creative?.phone) : null; if (to) return { title: 'Call now', url: `tel:${to}`, phone: to };
  return ad.url ? { title: ad.cta && ad.cta !== 'Call now' ? ad.cta : 'Learn more', url: ad.url } : null;      // never "Call now" on a link
}
