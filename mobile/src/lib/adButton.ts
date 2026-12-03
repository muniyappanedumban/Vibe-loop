// What an ad's button does. "Call now" (features.adCallButton, OFF): the server sends the business's own reviewed number, and only to adults.
// "Message us" opens a chat with the business; "Join group" joins the one public group the ad is for (features.publicGroups).
type Creative = { id?: string; format?: string; phone?: string | null; group?: { id: string; title: string } | null };
type Ad = { cta?: string | null; url?: string | null; creative?: Creative | null };
export type AdButton = { does: 'call' | 'link'; title: string; url: string; phone?: string } | { does: 'chat'; title: string; id: string } | { does: 'group'; title: string; id: string; group: string };
/** Digits only, or nothing: a number with codes like * or # could do something other than call. */
const dial = (n?: string | null) => { const d = (n ?? '').replace(/[\s().-]/g, ''); return /^\+?\d{7,15}$/.test(d) ? d : null; };
export function adButton(ad: Ad | null, f: { adCallButton?: boolean; publicGroups?: boolean }): AdButton | null {
  if (!ad) return null; const c = ad.creative;
  const to = f.adCallButton === true ? dial(c?.phone) : null; if (to) return { does: 'call', title: 'Call now', url: `tel:${to}`, phone: to };
  if (c?.format === 'click_to_chat' && c.id) return { does: 'chat', title: 'Message us', id: c.id };
  if (c?.format === 'group_invite' && c.group && f.publicGroups === true) return { does: 'group', title: 'Join group', id: c.group.id, group: c.group.title };
  return ad.url ? { does: 'link', title: ad.cta && !['Call now', 'Message us', 'Join group'].includes(ad.cta) ? ad.cta : 'Learn more', url: ad.url } : null;      // a link never promises more
}
