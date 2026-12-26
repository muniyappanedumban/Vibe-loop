// My own avatar (features.myAvatar, OFF; backend app/my_avatar.py): the recipe, what may stand in it, the drawing in layers, and the checks. Pure (test/myAvatar.test.ts).
// The drawing uses the shapes of the avatar with moods (moods.ts), pulled wider, longer or narrower by the steps of the recipe, in the same box of 120 round 0,-2.
import { between } from './crumbs';
import { BEHIND, BODY, FRONT, HEAD, box, darker, oval, type Face, type Part } from './moods';

export const NAMES = ['wide', 'jaw', 'chin', 'top', 'high', 'low', 'eyeW', 'eyeH', 'eyeGap', 'eyeTilt', 'browUp', 'browTilt', 'noseW', 'noseL', 'noseOut', 'lipW', 'lipFull', 'chinOut'] as const, MOST = 8, BODY_MOST = 2;
export const HAIRS = ['None', 'Short', 'Fade', 'Curls', 'Waves', 'Bob', 'Long', 'Bun', 'Headscarf', 'Turban'] as const, BEARDS = ['None', 'Stubble', 'Moustache', 'Beard'] as const, GLASSES = ['None', 'Round', 'Square'] as const, EXTRAS = ['None', 'Earrings', 'Bindi'] as const, STYLES = ['Soft', 'Clay', 'Comic'] as const;
export const SKINS = ['#F8D8C0', '#E8B890', '#C88860', '#A87048', '#906040', '#603828'], HAIR_COLOURS = ['#181010', '#382018', '#582818', '#906030', '#888888', '#D8D8D8', '#A83030'], LIPS = ['#C07070', '#A85050', '#884038', '#C03050', '#E07888'], EYES = ['#201810', '#402818', '#685028', '#587058', '#5878A0'], CLOTHS = ['#20A098', '#F08828', '#B02030', '#3070F8', '#F8D048', '#F8F8F8', '#702888', '#202830'];
type Step = (typeof NAMES)[number];
export type Recipe = { shape: Record<Step, number>; style: (typeof STYLES)[number]; skin: string; hair: (typeof HAIRS)[number]; hairColour: string; cloth: string; lips: string; eyes: string; beard: (typeof BEARDS)[number]; glasses: (typeof GLASSES)[number]; brows: number; extra: (typeof EXTRAS)[number]; /** of the body under the head, on the page of moving people: -2 to 2 */ build: number; height: number };
export type Word = 'good' | 'fair' | 'weak'; export type Quality = { word: Word; light: Word; angle: Word; photos: number; mixed?: boolean };
export type Wearing = { clothes: string | null; ground: string | null };
export type Clothes = { id: string; name: string; festival: string[]; main: string; trim: string; neck: 'round' | 'vee' | 'collar' | 'open'; drape?: string }; export type Ground = { id: string; name: string; festival: string[]; parts: Part[]; /** in a tall picture everything above this line hangs from the upper edge, the rest stands below */ hang?: number };
export type Mine = { recipe: Recipe; wear: Wearing; level: 1 | 2; made: 'photo' | 'hand'; quality?: Quality | null; at: number; used: number };
export type Offer = { mine: Mine | null; agreed: boolean; /** a yes to any text, so it can be taken back */ gave?: boolean; photos: number; styles: string[]; levels: string[]; keepDays: number; clothes: Clothes[]; grounds: Ground[] };

const one = <T,>(l: readonly T[], v: unknown, d: T): T => (l.includes(v as T) ? (v as T) : d), colour = (v: unknown, d: string) => (typeof v === 'string' && /^#[0-9a-f]{6}$/i.test(v) ? v.toUpperCase() : d), obj = (v: unknown): any => (v && typeof v === 'object' ? v : {});
export const step = (v: unknown): number => (typeof v === 'number' && Number.isFinite(v) ? Math.max(-MOST, Math.min(MOST, Math.round(v))) + 0 : 0);
const body = (v: unknown): number => Math.max(-BODY_MOST, Math.min(BODY_MOST, step(v))) + 0;
export const START: Recipe = { shape: Object.fromEntries(NAMES.map(n => [n, 0])) as Recipe['shape'], style: 'Soft', skin: SKINS[2], hair: 'Short', hairColour: HAIR_COLOURS[0], cloth: CLOTHS[0], lips: LIPS[1], eyes: EYES[1], beard: 'None', glasses: 'None', brows: 1, extra: 'None', build: 0, height: 0 };
/** Only what can be drawn and kept; anything else (points, a picture) is dropped here already. */
export const cleanRecipe = (v: any, d: Recipe = START): Recipe => { const o = obj(v), s = obj(o.shape); return { shape: Object.fromEntries(NAMES.map(n => [n, step(s[n] ?? d.shape[n])])) as Recipe['shape'], style: one(STYLES, o.style, d.style), skin: colour(o.skin, d.skin), hair: one(HAIRS, o.hair, d.hair), hairColour: colour(o.hairColour, d.hairColour), cloth: colour(o.cloth, d.cloth), lips: colour(o.lips, d.lips), eyes: colour(o.eyes, d.eyes),
  beard: one(BEARDS, o.beard, d.beard), glasses: one(GLASSES, o.glasses, d.glasses), brows: one([0, 1, 2], o.brows, d.brows), extra: one(EXTRAS, o.extra, d.extra), build: body(o.build ?? d.build), height: body(o.height ?? d.height) }; };
export const cleanQuality = (v: any): Quality | null => { const o = obj(v), w: Word[] = ['good', 'fair', 'weak']; return w.includes(o.word) && w.includes(o.light) && w.includes(o.angle) && Number.isInteger(o.photos) && o.photos >= 1 && o.photos <= 5 ? { word: o.word, light: o.light, angle: o.angle, photos: o.photos, ...(o.mixed === true ? { mixed: true } : {}) } : null; };
/** What was found in photos goes over the avatar one has; what no photo can say (style, earrings, build, height) stays, and so does the colour of the clothes unless they were seen below the face. */
export const fromPhotos = (found: any, was: Recipe = START): Recipe => cleanRecipe({ ...was, ...obj(found), style: was.style, cloth: obj(found).cloth ?? was.cloth, extra: was.extra, build: was.build, height: was.height }, was);
export const plainWear = (o: Pick<Offer, 'clothes' | 'grounds'>, w?: Wearing | null): Wearing => ({ clothes: o.clothes.some(c => c.id === w?.clothes) ? w!.clothes : null, ground: o.grounds.some(g => g.id === w?.ground) ? w!.ground : null });

/** The head to begin with: the kept one when it is offered, else one that is. */
export const levelOf = (levels: string[], kept?: number | null): 1 | 2 => { const has = (n: 1 | 2) => levels.includes(n === 1 ? 'light' : 'standard'); return kept === 2 && has(2) ? 2 : has(1) ? 1 : 2; };
/** What the page stands on: whose avatar, the row it began from (its `at`; null: none), and whether something from photos is not kept yet. */
export type Seat = { who: string; at: number | null; photo: boolean };
/** Must the page take what the server says now, and let go of what is on it? When the account, or the row under it, is another one (deleted here, on another phone, or by taking the yes back), or when the yes for photo work is gone. */
export const mustTake = (was: Seat | null, now: { who: string; at: number | null; agreed: boolean }): boolean => !was || was.who !== now.who || was.at !== now.at || (was.photo && !now.agreed);
/** What is sent to be kept. was: the row it began from; the server refuses when that is gone or newer. made stays what it was: something from photos never turns into something made by hand. */
export const toKeep = (r: Recipe, wear: Wearing, level: 1 | 2, made: Mine['made'], was: number | null, q?: Quality | null) => ({ recipe: r, wear, level, was, made, ...(made === 'photo' && q ? { own: true, quality: q } : {}) });
/** Is this a copy the photo picker made for this app (then it may be deleted), and not a photo of the person's own? */
export const isPickedCopy = (uri: string, cache: string): boolean => { const u = uri.replace('file:///private/', 'file:///'), c = cache.replace('file:///private/', 'file:///').replace(/\/*$/, '/'); return u.startsWith('file:') && !u.includes('/../') && c.length > 9 && (u.startsWith(c) || /\/(Caches|cache)\/ImagePicker\//.test(u)); };

// ---------- the drawing ----------
const n = (v: number) => (Math.round(v * 100) / 100).toString(), ramp = (a: number, b: number, x: number) => Math.max(0, Math.min(1, (x - a) / (b - a)));
/** Moves every point of a path that has only absolute points in pairs (M, L, C, Q). */
export const pull = (d: string, f: (x: number, y: number) => [number, number]): string => d.replace(/[A-Za-z][^A-Za-z]*/g, c => { if (/^[^MLCQ]/.test(c)) return c; const v = (c.slice(1).match(/-?\d*\.?\d+/g) ?? []).map(Number); let o = c[0]; for (let i = 0; i + 1 < v.length; i += 2) { const [x, y] = f(v[i], v[i + 1]); o += `${i ? ' ' : ''}${n(x)} ${n(y)}`; } return o; });
const FADE_BACK = 'M-22-13C-23-37 23-37 22-13L23-2-23-2Z';
export type Layers = { ground: Part[]; back: Part[]; body: Part[]; front: Part[]; head: string };
/** ground: behind it all; back: hair behind the shoulders, turned with the head; body: clothes; front: the head. Each is its own layer, so any of them can be left out. */
export function drawMe(r: Recipe, w: { clothes?: Clothes | null; ground?: Ground | null } = {}, e: Face = {}): Layers {
  const s = (k: Step) => r.shape[k] / MOST, tone = (c: string) => (r.style === 'Clay' ? between(c, '#C9B8A8', 0.28) : c), ink = '#1C1420', edge = r.style === 'Comic' ? { s: ink, w: 1.5 } : {};
  const f = (x: number, y: number): [number, number] => [x * (1 + 0.1 * s('wide') + 0.13 * s('jaw') * ramp(4, 16, y) + 0.2 * s('chin') * ramp(18, 28, y) + 0.09 * s('top') * ramp(-8, -26, y)), y > 0 ? y * (1 + 0.13 * s('low')) : y * (1 + 0.12 * s('high'))], P = (d: string) => pull(d, f), far = f(22, 2)[0], drop = f(0, 28)[1] - 28;
  const ox = (e.lx ?? 0) * 5, oy = (e.ly ?? 0) * 4, skin = tone(r.skin), sh = darker(skin, 0.2), hc = tone(r.hairColour), cc = tone(r.cloth), scarf = r.hair === 'Headscarf', turban = r.hair === 'Turban', bare = !scarf, head = P(HEAD), hair = r.hair;
  const back: Part[] = [], body: Part[] = [], F: Part[] = [], c = w.clothes, main = tone(c?.main ?? '#2F6FFF'), trim = tone(c?.trim ?? '#1E4FC4');
  if (BEHIND[hair]) back.push({ d: P(BEHIND[hair]), f: hc, ...edge }); if (hair === 'Bun') back.push({ d: oval(-ox * 0.4, f(0, -40)[1], 12), f: hc, ...edge }); if (hair === 'Fade') back.push({ d: P(FADE_BACK), f: hc, o: 0.55 });
  if (hair === 'Curls') for (let i = 0; i < 13; i++) { const a = Math.PI * 0.92 + (i / 12) * Math.PI * 1.16, [x, y] = f(Math.cos(a) * 24, -8 + Math.sin(a) * 23); back.push({ d: oval(x, y, 11.5), f: hc }); }
  body.push({ d: box(-10, 14, 20, 36 + drop, 6), f: sh }, { d: BODY, f: main, ...edge }); const neck = c?.neck ?? 'round';
  body.push(scarf ? { d: oval(0, 41, 13, 14), f: cc } : neck === 'vee' ? { d: 'M-12 40Q0 46 12 40L0 62Z', f: skin } : { d: oval(0, 41, 13, 8), f: skin });
  if (neck === 'round' && bare) body.push({ d: 'M-13 41Q0 58 13 41', s: trim, w: 2.4 }); if (neck === 'vee' && bare) body.push({ d: 'M-13 40L0 63 13 40', s: trim, w: 2.4 });
  if (neck === 'collar') body.push({ d: 'M-14 39L-4 47-9 55-18 43Z', f: darker(main, 0.1), s: trim, w: 0.9 }, { d: 'M14 39L4 47 9 55 18 43Z', f: darker(main, 0.1), s: trim, w: 0.9 }, { d: 'M0 48V150', s: trim, w: 1.6 });
  if (neck === 'open') body.push({ d: 'M-9 44Q0 52 9 44L12 150-12 150Z', f: trim }, { d: 'M-12 40L-15 60-9 150M12 40L15 60 9 150', s: darker(main, 0.3), w: 1.6 });
  if (c?.drape) body.push({ d: 'M-34 45Q-22 42-14 44 12 62 46 104L46 150L20 150Q-8 84-42 62Z', f: tone(c.drape), clip: 'body' }, { d: 'M-34 47Q0 66 22 150', s: trim, w: 2, clip: 'body' });
  body.push({ d: oval(34, 84, 30, 40), f: '#1E0032', o: 0.13, clip: 'body' });
  if (bare) { for (const q of [-1, 1]) F.push({ d: oval(q * far + ox * 0.5, 2, 5), f: q < 0 ? skin : sh, ...edge }); if (r.extra === 'Earrings') for (const q of [-1, 1]) F.push({ d: oval(q * (far + 1) + ox * 0.5, 9, 2.6), f: '#F0B429' }); }
  F.push({ d: head, f: skin, ...edge }, { d: oval(far + 3 + ox, 6, 15, 34 + drop), f: '#5A0A28', o: r.style === 'Comic' ? 0.18 : 0.12, clip: 'head' });
  const ex = 9 + 1.8 * s('eyeGap'), ey = -1 + oy, ew = 4.2 * (1 + 0.28 * s('eyeW')), eh = 3.1 * (1 + 0.4 * s('eyeH')), tilt = 1.4 * s('eyeTilt'), nl = 6.5 + 2 * s('noseL'), nw = 2.7 * (1 + 0.45 * s('noseW')), my = 15.5 + 1.4 * s('noseL') + 0.6 * drop + oy, mw = 6.4 * (1 + 0.26 * s('lipW')), full = 1.5 * (1 + 0.6 * s('lipFull')), mx = ox * 1.1, op = e.open ?? 0, sm = e.smile ?? 0.8;
  if (r.beard === 'Beard' || r.beard === 'Stubble') F.push({ d: `M-40 1Q${n(-far + 5 + ox)} 9 ${n(-mw - 3 + mx)} ${n(my - 4)}Q${n(mx)} ${n(my - 6.6)} ${n(mw + 3 + mx)} ${n(my - 4)}Q${n(far - 5 + ox)} 9 40 1L40 60L-40 60Z`, f: hc, o: r.beard === 'Beard' ? 1 : 0.26, clip: 'head' });
  for (const q of [-1, 1]) F.push({ d: oval(q * (ex + 4) + ox * 1.1, 9 + oy, 4.4, 3), f: '#FF505A', o: r.beard === 'Beard' ? 0.1 : 0.2 });
  for (const q of [-1, 1]) { const x = q * ex + ox, a = [x - ew, ey + q * tilt], b = [x + ew, ey - q * tilt], shut = (e.blink ?? 0) > 0.6 || (e.wink && q === 1);
    if (shut) F.push({ d: `M${n(a[0])} ${n(a[1])}Q${n(x)} ${n(ey + (e.happy || e.wink ? -3.5 : 2.8))} ${n(b[0])} ${n(b[1])}`, s: '#24121A', w: 1.7 });
    else F.push({ d: `M${n(a[0])} ${n(a[1])}Q${n(x)} ${n(ey - eh * 1.75)} ${n(b[0])} ${n(b[1])}Q${n(x)} ${n(ey + eh * 1.55)} ${n(a[0])} ${n(a[1])}Z`, f: '#FFFFFF' }, { d: oval(x + (e.lx ?? 0) * 1.1, ey - 0.1, Math.min(2.5, eh * 0.84)), f: tone(r.eyes) }, { d: oval(x + (e.lx ?? 0) * 1.1, ey - 0.1, Math.min(1.25, eh * 0.42)), f: '#0C080C' }, { d: oval(x + 0.9, ey - 1, 0.7), f: '#FFFFFF' }, { d: `M${n(a[0])} ${n(a[1])}Q${n(x)} ${n(ey - eh * 1.75)} ${n(b[0])} ${n(b[1])}`, s: '#24121A', w: 1.2 });
    const v = ey - 7.4 - 1.7 * s('browUp') - (e.brow ?? 0) * 2, bt = q * 1.5 * s('browTilt'); F.push({ d: `M${n(x - ew - 0.4)} ${n(v + bt + (q < 0 ? 0.9 : 0))}Q${n(x)} ${n(v - 1.7)} ${n(x + ew + 0.4)} ${n(v - bt + (q > 0 ? 0.9 : 0))}`, s: scarf || turban || hair === 'None' ? between(r.hairColour, '#4A2C20', 0.3) : darker(hc, 0.1), w: [1.2, 1.9, 2.8][r.brows] }); }
  const nx = ox * 1.4, ny = 1.5 + nl + oy; F.push({ d: `M${n(nx - 0.6)} ${n(1 + oy)}Q${n(nx + 1)} ${n(ny - 2)} ${n(nx + nw)} ${n(ny - 0.6)}Q${n(nx)} ${n(ny + 1.4)} ${n(nx - nw)} ${n(ny - 0.6)}`, s: sh, w: 1.5 });
  if (r.beard === 'Beard') F.push({ d: oval(mx, my + 0.4, mw + 0.6, 3 + op * 3), f: darker(skin, 0.12) });
  if (op > 0.12) F.push({ d: `M${n(mx - mw)} ${n(my - 1)}Q${n(mx)} ${n(my - 3)} ${n(mx + mw)} ${n(my - 1)}Q${n(mx + mw * 0.8)} ${n(my + 2 + op * 8)} ${n(mx)} ${n(my + 2 + op * 8)}Q${n(mx - mw * 0.8)} ${n(my + 2 + op * 8)} ${n(mx - mw)} ${n(my - 1)}Z`, f: '#5B1220', s: tone(r.lips), w: 1.4 }, { d: oval(mx, my - 0.8, mw * 0.72, 1.3), f: '#FFFFFF' });
  else { const l = my - sm * 1.5, m = my + sm * 2.6; F.push({ d: `M${n(mx - mw)} ${n(l)}Q${n(mx - mw * 0.35)} ${n(m - full * 2.4)} ${n(mx)} ${n(m - full * 1.5)}Q${n(mx + mw * 0.35)} ${n(m - full * 2.4)} ${n(mx + mw)} ${n(l)}Q${n(mx)} ${n(m + full * 2.6)} ${n(mx - mw)} ${n(l)}Z`, f: tone(r.lips) }, { d: `M${n(mx - mw)} ${n(l)}Q${n(mx)} ${n(m)} ${n(mx + mw)} ${n(l)}`, s: darker(tone(r.lips), 0.45), w: 1 }); }
  if (r.beard === 'Moustache' || r.beard === 'Beard') F.push({ d: `M${n(mx - mw - 1.6)} ${n(my - 0.4)}Q${n(mx - mw * 0.6)} ${n(my - 6)} ${n(mx)} ${n(my - 4)}Q${n(mx + mw * 0.6)} ${n(my - 6)} ${n(mx + mw + 1.6)} ${n(my - 0.4)}Q${n(mx + mw * 0.5)} ${n(my - 2.4)} ${n(mx)} ${n(my - 2)}Q${n(mx - mw * 0.5)} ${n(my - 2.4)} ${n(mx - mw - 1.6)} ${n(my - 0.4)}Z`, f: hc });
  if (r.extra === 'Bindi') F.push({ d: oval(ox * 1.1, f(0, -10)[1] + oy, 1.5), f: '#C81E3A' });
  if (hair === 'Long' || hair === 'Waves') F.push({ d: P('M-24-1C-26-39 26-39 24-1C20-30-20-30-24-1Z'), f: hc });
  if (FRONT[hair]) F.push({ d: P(FRONT[hair]), f: hc, ...edge }); if (hair === 'Curls') for (let i = 0; i < 7; i++) { const a = Math.PI * 1.1 + (i / 6) * Math.PI * 0.8, [x, y] = f(Math.cos(a) * 17, -9 + Math.sin(a) * 17); F.push({ d: oval(x + ox * 0.3, y, 8), f: hc }); }
  if (scarf) F.push({ d: `${P('M-28 2C-31-42 31-42 28 2 30 26 20 38 24 52L-24 52C-20 38-30 26-28 2Z')}${oval(ox * 0.3, 1 + drop * 0.5, 18.5 * (far / 22), 24.5 + drop * 0.5)}`, f: cc, even: true, ...edge }, { d: 'M-16 30Q4 42 22 24', s: darker(cc, 0.25), w: 1.4 });
  if (turban) F.push({ d: P('M-27-6C-34-50 34-50 27-6 20-17 9-23 0-13-9-23-20-17-27-6Z'), f: cc, ...edge }, { d: P('M-27-8Q-6-21 9-34M-25-18Q-10-28 0-37M27-8Q12-21-6-35M25-18Q14-27 6-35'), s: darker(cc, 0.24), w: 1.3 });
  if (r.glasses !== 'None') F.push(...[-1, 1].map((q): Part => ({ d: r.glasses === 'Round' ? oval(q * ex + ox, ey, 6.8) : box(q * ex + ox - 6.8, -7 + oy, 13.6, 12, 3), s: '#16161C', w: 1.6 })), { d: `M${n(ox - ex + 6.8)} ${n(ey - 1)}Q${n(ox)} ${n(ey - 2.6)} ${n(ox + ex - 6.8)} ${n(ey - 1)}`, s: '#16161C', w: 1.6 });
  return { ground: w.ground?.parts ?? [], back, body, front: F, head };
}

// ---------- the checks (section 42) ----------
export type Seen = { uneven: number; eyes: number; px: number } | null; export type CheckKey = 'even' | 'eyes' | 'holes' | 'size' | 'contrast';
const light = (h: string) => { const v = [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255); return 0.299 * v[0] + 0.587 * v[1] + 0.114 * v[2]; }, apart = (a: string, b: string) => Math.hypot(...[1, 3, 5].map(i => (parseInt(a.slice(i, i + 2), 16) - parseInt(b.slice(i, i + 2), 16)) / 255));
/** One row for each thing that can be wrong. seen: what the photos said (null when it was made by hand), holes: open edges of the 3D head (null when it was not drawn here), behind: the colour behind it. The words come from the page (says). */
export function checks(r: Recipe, x: { seen?: Seen; holes?: number | null; behind?: string | null }, says: (k: CheckKey, ok: boolean) => string): { key: CheckKey; ok: boolean; says: string }[] {
  const hair = r.hair === 'None' ? r.skin : r.hair === 'Headscarf' || r.hair === 'Turban' ? r.cloth : r.hairColour, out: [CheckKey, boolean | null][] = [
    ['even', x.seen ? x.seen.uneven <= 0.045 : null], ['eyes', x.seen ? x.seen.eyes > -6.5 && r.shape.eyeH > -7 : r.shape.eyeH > -7], ['holes', x.holes === undefined || x.holes === null ? null : x.holes === 0], ['size', x.seen ? x.seen.px >= 180 : null],
    ['contrast', !x.behind || (apart(hair, x.behind) > 0.16 && apart(r.skin, x.behind) > 0.13 && Math.max(Math.abs(light(hair) - light(x.behind)), Math.abs(light(r.skin) - light(x.behind))) > 0.1)]];
  return out.filter((q): q is [CheckKey, boolean] => q[1] !== null).map(([key, ok]) => ({ key, ok, says: says(key, ok) }));
}
/** The colour a background mostly is: its first part is the whole square. */
export const behindOf = (g?: Ground | null): string | null => { const c = g?.parts[0]?.f; return c && /^#[0-9a-f]{6}$/i.test(c) ? c : null; };
/** The name every finished picture has on this phone (avatarFiles.ts deletes them by it). The server marks a picture by its file, not by this. */
export const FILE = 'my-avatar';
