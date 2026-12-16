// The small rules of three RAJI parts (owner, 16 Dec; release 23; all OFF), apart from the screens so they can be tested:
// where a memory came from (rajiMemoryFrom), the source under an answer (rajiSources), and showing RAJI the screen (rajiScreen).
export type Source = { kind: 'help' | 'shop' | 'site'; title: string; says: string; at: number | null; slug?: string; productId?: string; url?: string; site?: string; readAt?: number; dated?: boolean };
export type Told = { by?: string; at?: number; editedAt?: number };
type Say = (key: string, text: string) => string;

/** "You said this in a chat on 12 Dec · sure". An old memory has no "by": then only the day is said. */
export function cameFrom(m: Told, day: (t: number) => string, say: Say): string {
  const d = m.at ? day(m.at) : '';
  const how = m.by === 'chat' ? say('app.lib.rajiTrust.chat', 'You said this in a chat on {d}') : m.by === 'talk' ? say('app.lib.rajiTrust.talk', 'You said this while talking on {d}') : m.by === 'guess' ? say('app.lib.rajiTrust.guess', 'RAJI guessed it and you said yes on {d}') : m.by === 'form' ? say('app.lib.rajiTrust.form', 'You wrote this on {d}') : say('app.lib.rajiTrust.old', 'You told RAJI on {d}');
  return [how.replace('{d}', d), m.editedAt ? say('app.lib.rajiTrust.changed', 'corrected on {d}').replace('{d}', day(m.editedAt)) : '', say('app.lib.rajiTrust.sure', 'sure')].filter(Boolean).join(' · ');
}
/** Where a source opens. A page of another website opens only when its address is a plain web address. */
export function sourceDoor(s: Source): { route: string; params: { slug: string } | { id: string } } | { url: string } | null {
  if (s.kind === 'help' && s.slug) return { route: 'HelpArticle', params: { slug: s.slug } };
  if (s.kind === 'shop' && s.productId) return { route: 'ShopProduct', params: { id: s.productId } };
  return s.kind === 'site' && /^https?:\/\/[^\s/]+/.test(s.url ?? '') ? { url: s.url! } : null;
}
/** Sharing is on only while the person said yes, the stream lives and the time they were given has not passed. */
export const sharingNow = (s: { id: string | null; until: number; alive: boolean }, now: number) => !!s.id && s.alive && now < s.until;
/** The picture that goes along: at most 1600 wide or high, never made bigger. */
export function shotSize(w: number, h: number, most = 1600): { w: number; h: number } | null { if (!(w > 0 && h > 0)) return null; const k = Math.min(1, most / Math.max(w, h)); return { w: Math.round(w * k), h: Math.round(h * k) }; }
