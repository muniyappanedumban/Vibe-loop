// What an ad's button does. "Call now" (features.adCallButton, OFF): the server sends the business's own reviewed number, and only to adults.
// "Message us" opens a chat with the business; "Join group" joins the one public group the ad is for (features.publicGroups).
import { adForm, type AdForm } from './adForm';
type Creative = { id?: string; format?: string; phone?: string | null; group?: { id: string; title: string } | null; leadForm?: { fields?: string[]; privacyUrl?: string; keptDays?: number; toList?: boolean } | null };
type Ad = { cta?: string | null; url?: string | null; creative?: Creative | null; learnRoute?: { id: string; name: string } | null; profile?: { id: string } | null };
export type AdButton = { does: 'call' | 'link'; title: string; url: string; phone?: string } | { does: 'chat'; title: string; id: string } | { does: 'group'; title: string; id: string; group: string } | { does: 'learn'; title: string; id: string } | { does: 'form'; title: string; form: AdForm } | { does: 'profile'; title: string; id: string };
/** Digits only, or nothing: a number with codes like * or # could do something other than call. */
const dial = (n?: string | null) => { const d = (n ?? '').replace(/[\s().-]/g, ''); return /^\+?\d{7,15}$/.test(d) ? d : null; };
export function adButton(ad: Ad | null, f: { adCallButton?: boolean; publicGroups?: boolean; adLeadForm?: boolean }): AdButton | null {
  if (!ad) return null; const c = ad.creative;
  const to = f.adCallButton === true ? dial(c?.phone) : null; if (to) return { does: 'call', title: 'Call now', url: `tel:${to}`, phone: to };
  if (c?.format === 'click_to_chat' && c.id) return { does: 'chat', title: 'Message us', id: c.id };
  if (c?.format === 'group_invite' && c.group && f.publicGroups === true) return { does: 'group', title: 'Join group', id: c.group.id, group: c.group.title };
  if (ad.learnRoute?.id) return { does: 'learn', title: 'Open in Learn Route', id: ad.learnRoute.id };      // R186 Learn Route ads: our own page of the listing, never a link out
  if (ad.profile?.id && (ad.cta === 'View profile' || ad.cta === 'Follow us')) return { does: 'profile', title: ad.cta, id: ad.profile.id };      // ads 26 Dec: they open the business's own profile, no link needed
  const title = ad.cta && !['Call now', 'Message us', 'Join group'].includes(ad.cta) ? ad.cta : 'Learn more';
  const form = f.adLeadForm === true ? adForm(c) : null; if (form) return { does: 'form', title, form };      // its short form, inside the ad (feed and Explore only)
  return ad.url ? { does: 'link', title, url: ad.url } : null;      // a link never promises more
}
/** The small drawing beside an ad's button: a bag for buying, a box for getting an app, a phone for reaching the business. Other buttons have none. */
export const adButtonArt = (title: string): string | null => (['Order now', 'Shop now'].includes(title) ? 'both.moment_adsloc_41' : ['Install', 'Download'].includes(title) ? 'both.moment_adsloc_42'
  : ['Contact us', 'Call now', 'Message us'].includes(title) ? 'both.moment_adsloc_43' : null);
