// LoopVib names and places (owner 16 Dec; features.ownNames, OFF, needs Skyline): our own words and layout for Home, Watch, Find and Talks.
// Admin may change any word (GET /app-config → ownNames); a person goes back to the plain look in settings (settings.ownLook.plain). Pure: no React.
export type OwnRow = { id: string; plain: string; name: string; from: string[] };
/** The app's copy of "own" in backend/app/data/plain_names.json (a test keeps the two equal). `from`: labels it replaces when they stand alone. */
export const OWN_NAMES: OwnRow[] = [
  { id: 'home', plain: 'Home', name: 'Home', from: [] }, { id: 'watch', plain: 'Videos', name: 'Watch', from: ['Flicks'] },
  { id: 'my24', plain: 'Stories', name: 'My 24', from: ['Blinks'] }, { id: 'keepsakes', plain: 'Pinned', name: 'Keepsakes', from: ['Glints'] },
  { id: 'line', plain: 'Not there yet', name: 'Today’s line', from: [] }, { id: 'cheer', plain: 'Cheers', name: 'Cheer', from: ['Glows'] },
  { id: 'passOn', plain: 'Repost', name: 'Pass on', from: ['Repost'] }, { id: 'together', plain: 'Tagged', name: 'Together', from: ['Tagged'] },
  { id: 'supporters', plain: 'Followers', name: 'Supporters', from: ['Followers', 'Fans'] }, { id: 'picks', plain: 'Following', name: 'My picks', from: ['Circle'] },
  { id: 'find', plain: 'Find', name: 'Find', from: ['Drift', 'Roam'] }, { id: 'talks', plain: 'Chats', name: 'Talks', from: ['Chats'] },
  { id: 'moods', plain: 'Moods', name: 'Moods', from: [] }, { id: 'hellos', plain: 'Requests', name: 'Hellos', from: ['Message requests'] },
  { id: 'make', plain: 'Create', name: 'Make', from: [] }];

/** settings.ownLook: every part starts as the design shows it, so only what the person changed is kept. */
export type OwnLook = { plain?: boolean; facesOff?: boolean; makeLeft?: boolean; videoSide?: boolean };
export type OwnCfg = { words?: Record<string, string>; mayGoBack?: boolean } | null | undefined;
/** Offered to this person at all (so the settings card shows). */
export const ownOffered = (features: any, cfg: OwnCfg): boolean => features?.ownNames === true && features?.skyline === true && !!cfg;
export const ownOn = (features: any, cfg: OwnCfg, look: OwnLook | null | undefined): boolean => ownOffered(features, cfg) && !(cfg!.mayGoBack !== false && look?.plain === true);
export const ownWordOf = (id: string, cfg: OwnCfg, plain = id): string => cfg?.words?.[id] || OWN_NAMES.find(r => r.id === id)?.name || plain;   // no row (Me, Calls): the plain name stays
const FROM = new Map(OWN_NAMES.flatMap(r => r.from.map(f => [f, r.id] as const)));
/** Our word for a label that stands alone, or null. Words inside a sentence stay plain. */
export const ownLabel = (label: string, cfg: OwnCfg): string | null => { const id = FROM.get(label); return id ? ownWordOf(id, cfg) : null; };
/** A language pack that has its own word for the plain name wins over an English word of ours. `say(key, plain)` = the pack's lookup. */
export const ownOrTranslated = (word: string, plain: string, say: (key: string, d: string) => string): string => {
  const own = say(`name.${word}`, ''); if (own) return own; const tr = say(`name.${plain}`, plain); return tr !== plain ? tr : word; };

export type Place = { id: string; plain: string; route: string };
/** The floating bar: three places and one button of its own. Every other page keeps its way in (search, the bell, the picture on top). */
export const OWN_GLOW: Place[] = [{ id: 'home', plain: 'Home', route: 'Home' }, { id: 'watch', plain: 'Videos', route: 'Motion' }, { id: 'me', plain: 'Me', route: 'Profile' }];
export const OWN_HUSH: Place[] = [{ id: 'talks', plain: 'Chats', route: 'Chats' }, { id: 'moods', plain: 'Moods', route: 'Vibes' }, { id: 'calls', plain: 'Calls', route: 'CallLog' }];
export const placeFor = (places: Place[], route: string | null | undefined, same: (r: string) => string = r => r): Place | null => places.find(p => p.route === route || same(p.route) === route) ?? null;

/** Talks: the people on top. Pinned ones first, then the newest; the rest of the list follows below, so nobody shows twice. */
export function facesOf<T extends { id: string; pinned?: boolean }>(rows: T[], n = 5): { faces: T[]; rest: T[] } {
  const faces = [...rows.filter(r => r.pinned), ...rows.filter(r => !r.pinned)].slice(0, n); const top = new Set(faces.map(r => r.id));
  return { faces, rest: rows.filter(r => !top.has(r.id)) };
}
/** Home: the first posts with a picture, one large and two beside it. Fewer than three: none, and the list stays as it is. */
export function mosaicOf<T extends { id: string }>(list: T[], picture: (p: T) => unknown): { big: T[]; rest: T[] } {
  const big = list.slice(0, 8).filter(p => !!picture(p)).slice(0, 3); if (big.length < 3) return { big: [], rest: list };
  const top = new Set(big.map(p => p.id)); return { big, rest: list.filter(p => !top.has(p.id)) };
}
/** "5 posts from people you picked": since the last visit, or of the last day when there was none. */
export const newFromPicks = (posts: { by: string; at: number }[], following: string[], since: number | null, now: number): number => { const from = since ?? now - 86_400_000; return posts.filter(p => p.at > from && following.includes(p.by)).length; };
/** Today's line of the stories row: how many of a person's stories are new. */
export const freshBy = (sparks: { id: string; by: string }[], seen: string[], by: string): number => sparks.filter(s => s.by === by && !seen.includes(s.id)).length;
/** One talk: pictures and videos, plans and links among the messages at hand. */
export const sharedOf = (m: { kind?: string | null; plan?: boolean; link?: boolean }[]) => ({ photos: m.filter(x => x.kind === 'image' || x.kind === 'video').length, plans: m.filter(x => x.plan).length, links: m.filter(x => x.link).length });
