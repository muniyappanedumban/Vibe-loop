// R186 Learn Route in the app (tab vibeloop4): pure helpers. The server decides what is shown (switches, verification, area);
// the app only shows the links it was given, so an unverified place never gets a Navigate button.
export type LrCategory = { id: string; name: string };
export type LrListing = { id: string; category: string; kind: 'physical' | 'online'; name: string; summary: string; price: 'free' | 'paid' | 'external';
  languages: string[]; address?: string; featured?: boolean; description?: string; priceText?: string; navigate?: string; open?: string; appLink?: string };

export const PRICE_WORD: Record<LrListing['price'], string> = { free: 'Free', paid: 'Paid', external: 'Priced by them' };

export function listingsPath(category: string, q: string, price: '' | LrListing['price']): string {
  const p = new URLSearchParams(); p.set('category', category);
  if (q.trim()) p.set('q', q.trim().slice(0, 80));
  if (price) p.set('price', price);
  return `/learn-route/listings?${p.toString()}`;
}

const NO_SCHEMES = new Set(['javascript', 'data', 'file', 'intent', 'content', 'vbscript', 'about', 'blob', 'vibeloop', 'http']);
/** An app link the phone may open: an app's own scheme, never a script, a file or one of our own screens. */
export const safeApp = (u: string) => /^[a-z][a-z0-9+.-]{1,30}:\/\//i.test(u) && !NO_SCHEMES.has(u.split(':', 1)[0].toLowerCase());

/** The actions a listing may show, in order: only links the server returned. */
export function actions(l: LrListing): { kind: 'navigate' | 'app' | 'open'; url: string }[] {
  const out: { kind: 'navigate' | 'app' | 'open'; url: string }[] = [];
  if (l.navigate && /^https:\/\//i.test(l.navigate)) out.push({ kind: 'navigate', url: l.navigate });
  if (l.appLink && safeApp(l.appLink)) out.push({ kind: 'app', url: l.appLink });
  if (l.open && /^https:\/\//i.test(l.open)) out.push({ kind: 'open', url: l.open });
  return out;
}
