// R153: "Customer enquiries" made in the app: a message button or a form, and where an ad runs. Pure; test/adEnquiry.test.ts.
// The server already has both formats (routes_ad_creatives.py); lib/adButton.ts shows them to people.
export const LEAD_WORDS: Record<string, string> = { name: 'Name', phone: 'Phone', email: 'Email', city: 'City' };
const mediaIdOf = (url: string) => /\/media\/([\w-]+)/.exec(url)?.[1] ?? '';
export type Enquiry = { how: 'chat' | 'form'; fields: string[]; privacyUrl: string };
/** Why a "Customer enquiries" campaign can't go on yet. `kinds`: the picture or video chosen. */
export function enquiryProblem(e: Enquiry, kinds: string[]): string | null {
  if (kinds.length !== 1) return 'Add a photo first.';
  if (e.how === 'chat') return null;
  if (kinds[0] !== 'image') return 'A form needs a photo, not a video.';
  if (!e.fields.length) return 'Choose what the form asks for.';
  return /^https:\/\/\S+\.\S+/.test(e.privacyUrl) ? null : 'Add the link to your privacy policy (https://).';
}
export const enquiryCreative = (e: Enquiry, ad: { title: string; body: string }, mediaUrl: string) => ({ format: e.how === 'chat' ? 'click_to_chat' : 'lead_form', title: ad.title, body: ad.body, media: [{ mediaId: mediaIdOf(mediaUrl) }],
  ...(e.how === 'chat' ? { cta: 'Message us' } : { cta: 'Contact us', leadForm: { fields: e.fields, privacyUrl: e.privacyUrl.trim() } }) });
export const towns = (s: string) => [...new Set(s.split(/[,\n]/).map(x => x.trim()).filter(x => x.length >= 2))];
/** The server's own limits, said on the page where the towns are typed. */
export const townsProblem = (s: string): string | null => { const l = towns(s); return l.length > 50 ? 'Up to 50 towns.' : l.some(x => x.length > 60) ? 'A town name is too long. Put commas between towns.' : null; };
/** Where the ad runs: around one place, or towns by name (as people wrote them in their profile). Nothing chosen: all of India. */
export function area(cities: string, at: { lat: number; lng: number; label: string } | null, km: number) {
  if (at) return { radius: { lat: at.lat, lng: at.lng, km, label: at.label } };
  const list = towns(cities);
  return list.length ? { cities: list } : {};
}
/** The extra words of a part (ads 26 Dec): sent back with every change, or the server takes them for removed. */
const WORD_KEYS = ['tagline', 'offer', 'brand', 'hashtags', 'terms', 'alt', 'captions', 'langs'] as const;
export type Part = Partial<Record<typeof WORD_KEYS[number], unknown>> & { job?: { id: string } | null; shop?: { items?: { id: string }[] } | null; service?: { id: string } | null; showFrom?: number | null; showUntil?: number | null; id: string; format: string; status: string; reviewNote?: string | null; title: string; body: string; cta: string; url?: string; media: { mediaId: string; headline?: string | null; link?: string | null }[]; leadForm?: object | null; style?: string | null; event?: object | null; group?: { id: string } | null };
/** The same part of the ad with new words, and a new picture when one was chosen: what PUT /business/creatives takes. */
export const partBody = (p: Part, title: string, body: string, mediaUrl?: string) => ({ format: p.format, title: title.trim(), body: body.trim(), cta: p.cta, url: p.url ?? '',
  media: mediaUrl && p.media.length === 1 ? [{ mediaId: mediaIdOf(mediaUrl) }] : p.media.map(m => ({ mediaId: m.mediaId, ...(m.headline ? { headline: m.headline } : {}), ...(m.link ? { url: m.link } : {}) })),
  ...(p.leadForm ? { leadForm: p.leadForm } : {}), ...(p.style ? { style: p.style } : {}), ...(p.event ? { event: p.event } : {}), ...(p.group ? { groupId: p.group.id } : {}),
  ...(p.job ? { jobId: p.job.id } : {}), ...(p.service ? { serviceId: p.service.id } : {}), ...(p.shop?.items?.length ? p.format === 'product_ad' ? { productId: p.shop.items[0].id } : { productIds: p.shop.items.map(x => x.id) } : {}),
  ...Object.fromEntries(WORD_KEYS.filter(k => p[k] != null).map(k => [k, p[k]])) });
