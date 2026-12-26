// What the pages of the craft lane are told, made from what the app has already (pure; test/live27.craft.test.ts). null = not enough, then nothing is drawn.
/** Several ways to go: the quickest, the cheapest where our team typed a fare, the shortest. The same way under two names stands once, so nothing is counted double. */
export type Way = { by: string; km: number; minutes: [number, number]; fare: { low: number; high: number } | null };
export type Tag = 'fast' | 'cheap' | 'short';
export function racers<W extends Way>(ways: W[]): { tag: Tag; way: W; part: number }[] {
  const mid = (w: Way) => (w.minutes[0] + w.minutes[1]) / 2, all = ways.filter(w => mid(w) > 0 && w.km > 0); if (all.length < 2) return [];
  const least = (l: W[], f: (w: W) => number) => l.reduce<W | null>((a, w) => (!a || f(w) < f(a) ? w : a), null), out: { tag: Tag; way: W; part: number }[] = [], fast = least(all, mid)!;
  const add = (tag: Tag, way: W | null) => { if (way && !out.some(o => o.way === way)) out.push({ tag, way, part: Math.max(0.12, mid(fast) / mid(way)) }); };
  const priced = all.filter(w => w.fare); add('fast', fast); if (priced.length > 1) add('cheap', least(priced, w => w.fare!.low)); add('short', least(all, w => w.km)); return out.length > 1 ? out : [];
}
/** A circle in the picture (360 x 480) as a piece of the whole photo, 0 to 1. The page shows the photo cut to 3:4, the same way as assets/live/mine.js. */
export function pieceOf(val: unknown, w: number, h: number): { sx: number; sy: number; sw: number; sh: number } | null {
  if (typeof val !== 'string' || !(w > 0) || !(h > 0)) return null; const n = val.split(',').map(Number); if (n.length !== 4 || n.some(x => !Number.isFinite(x))) return null;
  const [x0, y0, x1, y1] = [Math.max(0, n[0]), Math.max(0, n[1]), Math.min(360, n[2]), Math.min(480, n[3])]; if (x1 - x0 < 8 || y1 - y0 < 8) return null;
  const q = Math.min(w / 3, h / 4), cw = q * 3, ch = q * 4, x = (w - cw) / 2, y = (h - ch) * 0.35;
  return { sx: (x + x0 / 360 * cw) / w, sy: (y + y0 / 480 * ch) / h, sw: (x1 - x0) / 360 * cw / w, sh: (y1 - y0) / 480 * ch / h };
}
/** The things of the drawn room for which there is help here: each with the first kind that fits, by its id, else by its name (the admin adds kinds). */
const FITS: [string, string[], RegExp][] = [['ac', [], /\bac\b|air.?con|cooling/i], ['fan', [], /\bfan\b|electric/i], ['tv', [], /\btv\b|television/i], ['lamp', [], /\blamp|\blight|electric/i], ['sofa', ['deep', 'cleaning'], /sofa/i], ['plant', ['garden'], /garden|plant/i], ['shelf', ['tidy'], /tidy|shelf|carpent/i], ['floor', ['cleaning', 'deep'], /clean/i]];
export type Kind = { id: string; name: string };
export function roomThings(kinds: Kind[]): { id: string; name: string; kind: string }[] {
  return FITS.flatMap(([id, ids, re]) => { const k = ids.map(i => kinds.find(x => x.id === i)).find(Boolean) ?? kinds.find(x => re.test(x.name)); return k?.name ? [{ id, name: k.name.slice(0, 60), kind: k.id }] : []; });
}
/** A visit on its way: how far, by the helper's own time only. "At the door" comes from the helper's button, never from a clock, so the way stops just before the end. */
export type OnWay = { state: string; step: string | null; store: { name: string }; times: Record<string, number>; about: number | null; delay: { minutes: number; /** when the helper said so */ at?: number } | null };
export function doorOf(v: OnWay, now: number): { name: string; state: 'way' | 'here'; part: number | null; mins: number } | null {
  if (v.state !== 'yes' || (v.step !== 'way' && v.step !== 'here') || !v.store?.name) return null; if (v.step === 'here') return { name: v.store.name, state: 'here', part: 1, mins: 0 };
  // `about` is worked out when they set out: a delay told before that is in it already
  const late = v.delay && (v.delay.at === undefined || v.delay.at >= (v.times?.way ?? 0)) ? v.delay.minutes : 0, all = v.about ? v.about + late : 0, gone = v.times?.way ? (now - v.times.way) / 60_000 : null; if (!all || gone === null || gone < 0) return { name: v.store.name, state: 'way', part: null, mins: 0 };
  return { name: v.store.name, state: 'way', part: Math.min(0.95, gone / all), mins: Math.max(0, Math.round(all - gone)) };
}
/** The photos of the feed for the wall: one for each post, nothing locked, paid, hidden behind a video or from somebody I blocked (the caller gives the list without those). */
export const WALL = 22;
/** Only photos, and as a plain page: no paid boosts in it, and nothing is charged or counted as seen, because most of a page never hangs here. */
export const wallPath = (next: string | null) => `/feed/v2?mode=foryou&kind=photo&plain=true${next ? `&cursor=${encodeURIComponent(next)}` : ''}`;
export function wallOf(posts: any[], abs: (u: string) => string): { id: string; url: string; say: string }[] {
  const seen = new Set<string>(); return posts.flatMap(p => {
    if (!p?.id || seen.has(p.id) || p.sponsored || p.boosted || p.earlyAccess?.locked || ['thought', 'audio', 'question', 'link'].includes(p.kind)) return [];
    const one = p.media?.[0] ?? (p.mediaUrl ? { url: p.mediaUrl, kind: p.mediaKind } : null); if (!one?.url || (one.kind ?? p.mediaKind ?? 'image') !== 'image') return [];
    seen.add(p.id); return [{ id: p.id as string, url: abs(one.url), say: String(p.text ?? '').replace(/\s+/g, ' ').trim().slice(0, 60) }]; }).slice(0, WALL);
}
/** Why the door eye shows nobody: which of the four words a visit gets that is not on its way. */
export const noDoor = (v: { state: string; step: string | null }): 'wait' | 'working' | 'finished' | 'asked' | 'off' =>
  v.state === 'yes' && !v.step ? 'wait' : v.state === 'yes' && v.step === 'started' ? 'working' : v.state === 'came' || v.step === 'ended' ? 'finished' : v.state === 'asked' || v.state === 'search' ? 'asked' : 'off';
/** The things of a drawn evening, as the page numbers them. */
export const nightList = (val: unknown): number[] => (typeof val === 'string' ? val.split(',').map(Number).filter(n => Number.isInteger(n) && n >= 0 && n < 8).slice(0, 6) : []);
/** How lively each part is, made short enough for the page: the loudest of each step stays. */
export function shorter(l: number[], most = 600): number[] { if (l.length <= most) return l; const k = l.length / most; return Array.from({ length: most }, (_, i) => Math.max(...l.slice(Math.floor(i * k), Math.max(Math.floor(i * k) + 1, Math.floor((i + 1) * k))))); }
