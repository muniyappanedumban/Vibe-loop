// Camera first (owner, 27 Dec 2026; features.snapFirst, OFF): the + button, "Your story" and every other way to a new post or story open the camera over the whole
// screen at once. One tap takes the picture, a swipe left or right changes the look. The page with the colour cover and the Add box is gone. Pure, so test/snapFirst.test.ts covers it.
export type SnapMode = 'story' | 'post' | 'clip' | 'words' | 'live' | 'mood' | 'voice' | 'photo';
export const snapOn = (f: unknown) => (f as Record<string, unknown> | undefined)?.snapFirst === true;
/** Live only where its page is on, a clip only where this phone can film. */
export const snapModes = (o: { live: boolean; film: boolean }): SnapMode[] => (['story', 'post', 'clip', 'words', 'live'] as SnapMode[]).filter(m => (m === 'live' ? o.live : m === 'clip' ? o.film : true));
/** A Hush Mood from the same camera: photo, clip, words or voice, each only while the admin allows it. */
export const moodModes = (o: { photo: boolean; video: boolean; voice: boolean; film: boolean }): SnapMode[] => (['mood', 'clip', 'words', 'voice'] as SnapMode[]).filter(m => (m === 'mood' ? o.photo : m === 'clip' ? o.video && o.film : m === 'voice' ? o.voice : true));
type Params = Record<string, unknown> | undefined;
/** Opened with something in it already (a draft, a picture made elsewhere, a queued post): the camera never stands in front of that. */
export const HANDED = ['draftId', 'queued', 'captured', 'mediaUrl', 'fromHush', 'fromTeaser', 'fromLens', 'fromDual', 'dropped'] as const;
export const handedIn = (p: Params) => HANDED.some(k => !!p?.[k]);
/** What stands on the page: the camera, the picture (or words on a colour) over the whole screen, or the page with every setting. */
export function snapView(o: { on: boolean; closed: boolean; mode: 'post' | 'thought' | 'story'; media: number; words: boolean; all: boolean; handed: boolean; ready: boolean; text: boolean }): 'camera' | 'picture' | 'page' {
  if (!o.on || o.closed || o.mode === 'thought' || (o.all && (o.media || o.words || o.text))) return 'page';      // all settings only while there is something to set
  if (o.media) return 'picture';
  if (o.mode === 'story' && (o.words || o.text)) return 'picture';
  return o.ready && !o.handed && !o.text ? 'camera' : 'page';
}
export type RailItem = { key: string; name: string; lens?: boolean; amt?: number };
/** One row: the face lenses to the left of the plain camera, the looks to the right. */
export const railOf = (looks: { key: string; name: string; locked?: boolean; amt?: number }[], lenses: { id: string; name: string }[], plain: string): RailItem[] =>
  [...lenses.map(l => ({ key: l.id, name: l.name, lens: true })).reverse(), { key: 'none', name: plain }, ...looks.filter(l => l.key !== 'none' && !l.locked).map(l => ({ key: l.key, name: l.name, amt: l.amt }))];
/** Where each group of lenses begins in a row (the first thirty have no family). One group only: no jumps. */
export const lensJumps = (list: readonly { family?: string }[]): { key: string; at: number }[] => { const out: { key: string; at: number }[] = []; list.forEach((l, i) => { const key = l.family ?? 'thirty'; if (!out.some(o => o.key === key)) out.push({ key, at: i }); }); return out.length > 1 ? out : []; };
/** The camera's row comes back to the look in use, so only the lenses next to the plain camera can be tapped: they are doors to the lens camera. The first lens of each
    group stands there, so every group has its door; the rest keep their order. */
export const doorsFirst = <L extends { family?: string }>(list: readonly L[]): L[] => { const heads = lensJumps(list).map(j => list[j.at]); return heads.length ? [...heads, ...list.filter(l => !heads.includes(l))] : [...list]; };
export const railAt = (x: number, step: number, n: number) => Math.min(n - 1, Math.max(0, Math.round(x / step)));
/** The whole picture, as large as it fits: nothing is cut off that will be shared. */
export function fitIn(W: number, H: number, w?: number, h?: number) { if (!w || !h) return { w: W, h: H }; const k = Math.min(W / w, H / h); const fw = Math.round(w * k), fh = Math.round(h * k); return fw > W * 0.94 && fh > H * 0.9 ? { w: W, h: H } : { w: fw, h: fh }; }
