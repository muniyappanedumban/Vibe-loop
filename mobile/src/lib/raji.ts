import { num } from './locale';
// RAJI 1.0 (owner approved the preview, 13 Dec 2026): what POST /raji/ask answers and the small rules for showing it.
// The server decides everything (refusals, fixed answers, help-page answers, the free model, the daily limit); the app only shows it.
export type RajiCard = { id: string; name: string; line: string; googlePlay?: string; appStore?: string; comingSoon?: boolean };
export type RajiAnswer = { label: string; kind: 'refused' | 'fixed' | 'products' | 'app' | 'answer' | 'unknown' | 'limit' | 'needPoint' | 'places' | 'trip' | 'make' | 'part' | 'pet' | 'emergency' | 'directions' | 'contacts'; say: string; params?: any; group?: string;
  to?: RajiPlace | null; others?: RajiPlace[]; /** the route can be shown inside VibeMap */ inMap?: boolean; places?: RajiPlace[]; /** the middle of the area asked about, and the admin's map background */ at?: { lat: number; lng: number }; bg?: { url: string; credit?: string } | null; numbers?: { n: string; name: string }[]; hospitals?: RajiPlace[]; police?: RajiPlace[]; needPoint?: boolean; source?: string; total?: number | null; estimate?: boolean; items?: { place: string; area?: string; budget?: number | null; month?: string | null }[]; why?: string; fact?: string; /** pets: an urgent sign, or what the checked food list says */ level?: string; verdict?: string;
  cards?: RajiCard[]; sources?: { slug: string; title: string }[]; agree?: boolean; dated?: boolean; open?: string; left?: number | null };
export type RajiPlace = { id: string; name: string; kind: string; hours?: string | null; phone?: string | null; lat: number; lng: number; km?: number; /** from the place search: what it is, its area in words, open now (null = not known) */ what?: string; where?: string; open?: boolean | null };
export type RajiStatus = { on: boolean; label?: string; mine?: boolean; perDay?: number; left?: number | null };
export type RajiTurn = { q: string; a?: RajiAnswer; err?: string; /** sent along again on Try again */ at?: { lat: number; lng: number }; why?: string };
export const RAJI_MAX = 600;

export const askable = (t: string) => { const n = t.trim().length; return n >= 2 && n <= RAJI_MAX; };
/** The small line under an answer. Only a model's own answer can be wrong; fixed lines and help-page answers are ours. */
export function noteUnder(a: RajiAnswer): string {
  if (a.kind === 'answer') return `${a.label} · can be wrong, check important things`;
  if (a.kind === 'app') return `${a.label} · from LoopVib Help`;
  if (a.kind === 'places') return `${a.label} · ${a.source ?? 'LoopVib map data'}`;
  if (a.kind === 'pet') return `${a.label} · general advice, not a vet`;
  if (a.kind === 'trip') return `${a.label} · your own amounts, not prices`;
  return a.label;
}
/** Questions left today, or nothing to say (staff have no limit; fixed answers and refusals do not use it). */
export function leftToday(left: number | null | undefined): string {
  if (left == null) return '';
  return left === 0 ? "Today's questions are used. More tomorrow." : left === 1 ? '1 question left today' : `${left} questions left today`;
}
/** A store button is shown only for a card that has that link and has not been released. */
export const storeLinks = (c: RajiCard): { label: string; url: string }[] => c.comingSoon ? [] :
  [c.googlePlay ? { label: 'Android app', url: c.googlePlay } : null, c.appStore ? { label: 'iPhone app', url: c.appStore } : null].filter(Boolean) as { label: string; url: string }[];
export const STARTERS = ['What is 18% GST on ₹500?', 'How does my post reach more people?', 'How do I run an ad for my shop?', 'Who made LoopVib?'];
/** "1.2 km" / "300 m" for a place card. */
export const kmText = (km?: number) => km == null ? '' : km < 1 ? `${Math.round(km * 100) * 10} m` : `${km.toFixed(1)} km`;

// One door (APK 217 fault): the main RAJI chat asks the fixed rules first ({ rulesOnly: true }). 'pass' = no rule spoke, the chat answers itself.
// Answers with cards, places or a maker get one button to the page that shows them in full; nothing opens by itself.
// Numbers to call stand first, one tap from the phone's dialler.
export type RuleLine = { text: string; label: string; actions: { label: string; route?: string; url?: string; params?: any }[] };
export function ruleLine(a: any, q: string, $t: (key: string, en: string) => string = (_, en) => en): RuleLine | null {
  if (!a || a.kind === 'pass' || typeof a.say !== 'string' || !a.say) return null;
  const calls = (a.numbers ?? []).slice(0, 4).map((n: { n: string; name: string }) => ({ label: `${n.n} · ${n.name}`, url: `tel:${n.n}` }));
  const page = ['products', 'places', 'needPoint', 'trip', 'emergency', 'directions', 'pet'].includes(a.kind) ? [{ label: $t('app.lib.raji.show', 'Show'), route: 'RajiAsk', params: { text: q.slice(0, RAJI_MAX), full: true } }]
    : a.open === 'ContactSupport' ? [{ label: $t('app.screens.RjiAi.person', 'Get help from a person'), route: a.open }]
    : a.open ? [{ label: $t('app.lib.raji.open', 'Open'), route: a.open, ...(a.params ? { params: a.params } : {}) }] : [];
  return { text: a.say, label: a.label ?? 'RAJI', actions: [...calls, ...page] };
}

/** Where "Start directions" goes: the phone's own map app, to the place only. The starting point is the phone's own and is never put in the link. */
export function startLink(os: string, p: { lat: number; lng: number; name?: string }): string {
  const at = `${p.lat},${p.lng}`;
  return os === 'ios' ? `http://maps.apple.com/?daddr=${at}&dirflg=d` : os === 'android' ? `geo:0,0?q=${at}${p.name ? `(${encodeURIComponent(p.name)})` : ''}`
    : `geo:${at}?q=${at}`;
}
/** Library · RS Puram, Coimbatore · 1.2 km · Open now. Hours that aren't in the data are left out, never guessed. */
export const placeLine = (p: RajiPlace) => [p.what, p.where, kmText(p.km), p.open === true ? 'Open now' : p.open === false ? 'Closed now' : '', p.hours].filter(Boolean).join(' · ');
/** How far the small map must reach to show every place of the answer. */
export const mapReach = (places: RajiPlace[]) => Math.max(0.3, ...places.map(p => (p.km ?? 0) * 1.15));
/** An address somebody wrote: the phone's own map app looks it up. No map company is named. */
export const addressLink = (os: string, address: string): string => (os === 'ios' ? 'http://maps.apple.com/?q=' : 'geo:0,0?q=') + encodeURIComponent(address);

/** What a RAJI plan gives, in words anyone knows. The numbers are the admin's. */
export function planWords(f: Record<string, string | number>): string[] {
  const n = (v: string | number | undefined) => typeof v === 'number' && v > 0 ? num(v, 3) : null;
  const chat = n(f.chat), mem = n(f.memory), auto = n(f.automations);
  return [chat && `${chat} messages a day`, mem && `Remembers up to ${mem} things you tell it`, auto && `Up to ${auto} ${auto === '1' ? 'job' : 'jobs'} it does for you, like reminders and replies`,
    f.voice === 'advanced' ? 'Talk to RAJI, with more voice choices' : f.voice === 'basic' ? 'Talk to RAJI' : null].filter(Boolean) as string[];
}
