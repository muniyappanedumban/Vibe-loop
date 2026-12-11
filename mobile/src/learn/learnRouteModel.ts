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

/** The actions a listing may show, in order: only links the server returned. */
export function actions(l: LrListing): { kind: 'navigate' | 'app' | 'open'; url: string }[] {
  const out: { kind: 'navigate' | 'app' | 'open'; url: string }[] = [];
  if (l.navigate) out.push({ kind: 'navigate', url: l.navigate });
  if (l.appLink) out.push({ kind: 'app', url: l.appLink });
  if (l.open) out.push({ kind: 'open', url: l.open });
  return out;
}
