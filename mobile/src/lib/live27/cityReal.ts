// What the pages of calls, street and the way home are told, and the rules of "Walk me home" on the phone (pure; test/live27.city.test.ts).
export type Point = [number, number];
/** A line of the shared window: three figures for each number, 0 to 999. Anything else is no line. */
export function lineOf(val: unknown): Point[] | null {
  if (typeof val !== 'string' || !val || val.length % 6 || val.length > 240 || /\D/.test(val)) return null;
  return Array.from({ length: val.length / 6 }, (_, i): Point => [Number(val.slice(i * 6, i * 6 + 3)) / 999, Number(val.slice(i * 6 + 3, i * 6 + 6)) / 999]);
}
/** A heart, for whoever does not draw with a finger: two lines. */
export function heart(): Point[][] {
  const p = Array.from({ length: 41 }, (_, i): Point => { const a = i / 40 * Math.PI * 2; return [0.5 + 16 * Math.sin(a) ** 3 * 0.014, 0.4 - (13 * Math.cos(a) - 5 * Math.cos(2 * a) - 2 * Math.cos(3 * a) - Math.cos(4 * a)) * 0.0105]; });
  return [p.slice(0, 21), p.slice(20)];
}
/** The four cameras of a video call: how near and where to. The person stays in the middle third. */
export const CAMS = [{ k: 'Close', z: 1.25, x: 0, y: 0.03 }, { k: 'Medium', z: 1.08, x: 0.04, y: 0 }, { k: 'Very close', z: 1.5, x: -0.02, y: 0.06 }, { k: 'Wide', z: 1, x: 0, y: 0 }] as const;
export const TINT: Record<string, string> = { 'Night train': 'rgba(60,90,190,.16)', 'First light': 'rgba(255,150,80,.14)', 'Old studio': 'rgba(210,160,90,.18)' };

/* ---- walk me home ---- */
/** wake: can we ring a phone of theirs at all? */
export type Friend = { id: string; name: string; yes: boolean | null; wake?: boolean };
export type Heard = { asked: number; sent: number; opened: number };
/** mine: this phone owns the walk. clock: our server looked at it a moment ago. needs: there was an alarm. lock: it began with the lock of the app, so only that ends it and answers a question. secs: how long a question lasts. fine: they said so last. */
export type Walk = { id: string; mine: boolean; clock: boolean; needs: boolean; lock: boolean; secs: number; proof: boolean; fine: boolean; leftMs: number; hold: boolean; n: number; askMs: number | null; restMs: number; told: 'letgo' | 'lost' | 'time' | null; heard: Heard | null; place: boolean; goal?: string | null; metres?: number | null; there: boolean; friends: Friend[] };
export type WalkMine = { available: boolean; /** our own clock runs, so a walk may start */ clock: boolean; lockSecs: number; most: number; longest: number; askSecs: number; lostSecs: number; restSecs: number; people: { id: string; name: string }[]; walk: Walk | null; /** why the last one ended, when I did not end it myself */ last?: 'time' | 'closed' | null; asks: { id: string; name: string; yes: boolean | null }[] };
export type WalkState = 'before' | 'hold' | 'rest' | 'ask' | 'told' | 'lost' | 'net' | 'down';
/** How it stands, by the server's own answer. Without a connection the phone says so and nothing else: what the friends know is then not known here. */
export function stateOf(w: Walk | null, held: boolean, online: boolean): WalkState { return !w ? 'before' : !online ? 'net' : !w.clock ? 'down' : w.told === 'letgo' || w.told === 'time' ? 'told' : w.told === 'lost' ? 'lost' : w.askMs !== null ? 'ask' : held && w.hold ? 'hold' : 'rest'; }
/** What is known of an alarm, and never more: nobody reached until a letter was taken or somebody opened it. */
export const reached = (h: Heard | null): number => (h ? Math.max(h.sent, h.opened) : 0);
/** The countdown is read aloud three times only: at its start, at ten and at five seconds. was: the seconds at the last look, null = there was no question. */
export const sayAt = (was: number | null, now: number): boolean => was === null || [10, 5].some(k => was > k && now <= k && now > 0);
/** The age of a place: the server's own count plus what went by here since. */
export const ageOf = (atAgo: number, got: number, now: number): { n: number; min: boolean } => { const s = Math.max(0, Math.round((atAgo + now - got) / 1000)); return s < 120 ? { n: s, min: false } : { n: Math.floor(s / 60), min: true }; };
/** On the friend's phone a place goes when nothing was heard for so long, whatever the reason. */
export const PLACE_MS = 120_000;
/** The walk this phone remembers, for a start without a net. */
export const remembered = (raw: string | null, now: number): string | null => { try { const v = JSON.parse(raw ?? 'null'); return v && typeof v.id === 'string' && typeof v.until === 'number' && v.until > now ? v.id : null; } catch { return null; } };
/** Needs this word the lock? To end a walk that began with one: always. "I am fine": while we ask, and after an alarm. */
export const asksLock = (w: Walk | null, end: boolean): boolean => !!w && (w.needs || w.proof || w.lock && (end || w.askMs !== null));
/** Said with the second PIN and not confirmed by the server yet. id: the walk it was said for. */
export type Later = { of: string; id: string; path: string; body: Record<string, unknown> };
export const laterOf = (raw: string | null): Later | null => { try { const v = JSON.parse(raw ?? 'null'); return v && [v.of, v.id, v.path].every(x => typeof x === 'string') && v.body && typeof v.body === 'object' ? { of: v.of, id: v.id, path: v.path, body: v.body } : null; } catch { return null; } };
/** What the page shows until then, whatever the server still says of that walk: ended, or fine. Another walk is shown as it is. */
export const asSaid = (d: WalkMine, l: Later): WalkMine => { const w = d.walk, end = l.path.endsWith('/stop'); return w ? (w.id !== l.id ? d : { ...d, last: null, walk: end ? null : { ...w, told: null, askMs: null, heard: null, proof: false, fine: true, restMs: d.restSecs * 1000 } }) : { ...d, last: null }; };
/** Only the server's own yes ends it; a no is asked again, slower. */
export const laterWait = (status: number): number | null => (status === 200 ? null : status === 0 || status >= 500 ? 5000 : 60_000);
/** A place goes out with its age; after ten minutes it is none. t: when it was found. */
export const withAge = (p: { lat: number; lng: number; t: number } | null, now: number): { lat: number; lng: number; age: number } | {} => { const age = p ? Math.max(0, Math.round(now - p.t)) : 0; return p && age <= 600_000 ? { lat: p.lat, lng: p.lng, age } : {}; };
/** How far along the drawn way: by the metres that are left when a place was named, else by the time that is gone. Only a picture. */
export const partOf = (w: Walk, first: { metres: number | null; leftMs: number }): number => { const p = first.metres && w.metres != null ? 1 - w.metres / first.metres : 1 - w.leftMs / Math.max(1, first.leftMs); return Math.min(0.97, Math.max(0, p)); };
export const minsOf = (ms: number) => Math.max(0, Math.ceil(ms / 60_000));
/** When the phone speaks to the server: at once when the finger changes, every eight seconds else, and again after two when it did not go through. */
export const BEAT_MS = 8000, AGAIN_MS = 2000;
export const due = (s: { now: number; tried: number; ok: boolean; changed: boolean; busy: boolean }): boolean => s.changed ? !s.busy || s.now - s.tried > AGAIN_MS : s.now - s.tried >= (s.busy ? BEAT_MS * 2 : s.ok ? BEAT_MS : AGAIN_MS);
/** The people one may ask: chosen ones stay, never more than the admin allows. */
export const pickFriend = (l: string[], id: string, most: number): string[] => (l.includes(id) ? l.filter(x => x !== id) : l.length >= most ? l : [...l, id]);
export const minuteChoices = (longest: number) => [15, 30, 60, 120].filter(m => m <= longest);
const hueOf = (id: string) => { let h = 0; for (const c of id) h = (h * 31 + c.charCodeAt(0)) % 360; return h; };
export const forPicture = (l: Friend[]) => l.slice(0, 5).map(f => ({ name: f.name.split(' ')[0].slice(0, 24), hue: hueOf(f.id), ...(f.yes === null ? {} : { yes: f.yes }) }));
/** Is this walk mine? Its id begins with the walker's. */
export const isMine = (wid: string, me: string | null) => !!me && wid.startsWith(`${me}:`);

/* ---- the street, fans, a stay ---- */
export type Show = { id: string; title: string; host: string; hood: string; lights: number; mine: boolean };
export const showOf = (s: Show, over: boolean) => ({ id: s.id, name: s.host.slice(0, 24), title: s.title.slice(0, 80), hood: s.hood.slice(0, 60), lights: s.lights, mine: s.mine, over, hue: hueOf(s.id) });
/** Only my own stay that the owner said yes to and that is still ahead or running. */
export const keyFor = (r: { side: string; kind: string; state: string; until: number }, now: number): boolean => r.side === 'mine' && r.kind === 'stay' && r.state === 'yes' && r.until > now;
