// The drawn avatar with moods (features.avatarMoods, OFF): head and shoulders as paths, in a box of 144 round 0,0 (72 each way). Pure (test/friendParts.test.ts).
import { between } from './crumbs';
export const HAIRS = ['Long', 'Waves', 'Bob', 'Bun', 'Curls', 'Short', 'Fade', 'Headscarf'] as const, MOODS = ['Happy', 'Wow', 'Wink', 'Calm'] as const, EXTRAS = ['None', 'Glasses', 'Earrings', 'Beard'] as const;
export const SKINS = ['#F7CFB2', '#E8B48C', '#C98A5E', '#94603F', '#5F3725'], COLOURS = ['#17120F', '#5A2B18', '#D9532C', '#E0AE4F', '#1F9E9A', '#F0659A'];
export type Mood = (typeof MOODS)[number];
export type You = { hair: (typeof HAIRS)[number]; colour: number; skin: number; extra: (typeof EXTRAS)[number]; mood: Mood };
export const FIRST: You = { hair: 'Curls', colour: 5, skin: 2, extra: 'Glasses', mood: 'Happy' };
const one = <T,>(l: readonly T[], v: unknown, d: T): T => (l.includes(v as T) ? (v as T) : d), num = (v: unknown, n: number, d: number) => (Number.isInteger(v) && (v as number) >= 0 && (v as number) < n ? (v as number) : d);
/** What was kept on the phone, or the admin's first choice: only what can be drawn. */
export const cleanYou = (v: any, first: You = FIRST): You => ({ hair: one(HAIRS, v?.hair, first.hair), colour: num(v?.colour, COLOURS.length, first.colour), skin: num(v?.skin, SKINS.length, first.skin), extra: one(EXTRAS, v?.extra, first.extra), mood: one(MOODS, v?.mood, first.mood) });
export const surpriseYou = (r: () => number): You => { const p = <T,>(l: readonly T[]) => l[Math.min(l.length - 1, Math.floor(r() * l.length))]; return { hair: p(HAIRS), colour: Math.floor(r() * COLOURS.length) % COLOURS.length, skin: Math.floor(r() * SKINS.length) % SKINS.length, extra: p(EXTRAS), mood: p(MOODS) }; };
export const nextOf = <T,>(l: readonly T[], v: T): T => l[(l.indexOf(v) + 1) % l.length];
export const LOOKS = HAIRS.length * COLOURS.length * SKINS.length * EXTRAS.length * MOODS.length;
/** lx, ly: where the eyes look (-1 to 1). */
export type Face = { lx?: number; ly?: number; blink?: number; /** only one eye */ wink?: boolean; happy?: boolean; open?: number; smile?: number; brow?: number; tilt?: number };
/** The face at t seconds: it blinks and looks round by itself. */
export function faceAt(mood: Mood, t: number): Face {
  const alive = { blink: (t * 0.31) % 1 < 0.035 ? 1 : 0, lx: Math.sin(t * 0.6) * 0.5, ly: Math.sin(t * 0.43) * 0.25, tilt: Math.sin(t * 1.5) * 0.06 };
  return { ...alive, ...(mood === 'Happy' ? { happy: true, open: 0.55 + 0.2 * Math.sin(t * 3) } : mood === 'Wow' ? { open: 1, brow: 2.2 } : mood === 'Wink' ? { smile: 1.2, wink: (t * 0.5) % 1 < 0.45 } : { blink: 1, smile: 0.8 }) };
}
export type Part = { d: string; f?: string; s?: string; w?: number; o?: number; even?: boolean; clip?: 'head' | 'body' };
export const HEAD = 'M-22-8C-22-35 22-35 22-8 22 14 12 28 0 28-12 28-22 14-22-8Z', BODY = 'M-50 150L-50 96C-50 56-30 46-11 41L11 41C30 46 50 56 50 96L50 150Z';
export const CLIPS = { head: HEAD, body: BODY };
export const BEHIND: Record<string, string> = { Long: 'M-27-6C-31-43 31-43 27-6L31 50C16 57-16 57-31 50Z', Waves: 'M-26-6C-31-44 31-44 26-6 36 4 26 14 33 24 36 36 24 42 26 50 12 54-12 54-26 50-24 42-36 36-33 24-26 14-36 4-26-6Z', Bob: 'M-26-4C-31-42 31-42 26-4L29 18C24 27 14 25 12 18L-12 18C-14 25-24 27-29 18Z' };
export const FRONT: Record<string, string> = { Short: 'M-24-3C-29-40 28-44 24-3 21-15 14-20 4-19-6-18-18-17-24-3Z', Long: 'M-23 2C-26-37 26-37 23 2 19-14 9-22-1-25-5-14-16-9-23 2Z', Waves: 'M-23 0C-26-38 27-38 23 0 19-12 14-18 6-24-2-12-15-10-23 0Z', Bob: 'M-24-3C-26-37 26-37 24-3 12-13-10-13-24-3Z', Bun: 'M-23-5C-25-35 25-35 23-5 16-19-16-19-23-5Z', Fade: 'M-21-13C-21-36 21-36 21-13 12-22-12-22-21-13Z' };
const n = (v: number) => (Math.round(v * 100) / 100).toString();
export const oval = (x: number, y: number, a: number, b = a) => `M${n(x - a)} ${n(y)}a${n(a)} ${n(b)} 0 1 0 ${n(a * 2)} 0a${n(a)} ${n(b)} 0 1 0 ${n(-a * 2)} 0Z`;
export const box = (x: number, y: number, w: number, h: number, r: number) => `M${n(x + r)} ${n(y)}h${n(w - 2 * r)}a${n(r)} ${n(r)} 0 0 1 ${n(r)} ${n(r)}v${n(h - 2 * r)}a${n(r)} ${n(r)} 0 0 1 ${n(-r)} ${n(r)}h${n(2 * r - w)}a${n(r)} ${n(r)} 0 0 1 ${n(-r)} ${n(-r)}v${n(2 * r - h)}a${n(r)} ${n(r)} 0 0 1 ${n(r)} ${n(-r)}Z`;
export const darker = (h: string, t: number) => between(h, '#1a0820', t);
/** back: behind the shoulders and turned with the head; body: never turned; front: the head. */
export function drawYou(y: You, e: Face = {}): { back: Part[]; body: Part[]; front: Part[] } {
  const ox = (e.lx ?? 0) * 5, oy = (e.ly ?? 0) * 4, hc = COLOURS[y.colour], skin = SKINS[y.skin], sh = darker(skin, 0.2), scarf = y.hair === 'Headscarf', beard = y.extra === 'Beard' && !scarf; const back: Part[] = [], body: Part[] = [], F: Part[] = [];
  if (BEHIND[y.hair]) back.push({ d: BEHIND[y.hair], f: hc }); if (y.hair === 'Bun') back.push({ d: oval(-ox * 0.4, -40, 12), f: hc });
  if (y.hair === 'Curls') for (let i = 0; i < 13; i++) { const a = Math.PI * 0.92 + (i / 12) * Math.PI * 1.16; back.push({ d: oval(Math.cos(a) * 24, -8 + Math.sin(a) * 23, 11.5), f: hc }); }
  body.push({ d: box(-10, 14, 20, 36, 6), f: sh }, { d: BODY, f: '#2F6FFF' }, { d: oval(0, 41, 13, scarf ? 14 : 8), f: scarf ? hc : skin }, { d: oval(34, 84, 30, 40), f: '#1E0032', o: 0.13, clip: 'body' });
  if (!scarf) { F.push({ d: oval(-22 + ox * 0.5, 2, 5), f: skin }, { d: oval(22 + ox * 0.5, 2, 5), f: sh }); if (y.extra === 'Earrings') F.push({ d: oval(-23 + ox * 0.5, 9, 2.6), f: '#FFD23F' }, { d: oval(23 + ox * 0.5, 9, 2.6), f: '#FFD23F' }); }
  F.push({ d: HEAD, f: skin }, { d: oval(25 + ox, 6, 15, 34), f: '#5A0A28', o: 0.12, clip: 'head' });
  if (beard) F.push({ d: `M-23 2Q${n(-15 + ox)} 8 ${n(-10 + ox)} ${n(8 + oy)}L${n(10 + ox)} ${n(8 + oy)}Q${n(15 + ox)} 8 23 2L23 30L-23 30Z`, f: hc, clip: 'head' });
  for (const q of [-1, 1]) F.push({ d: oval(q * 13 + ox * 1.1, 9 + oy, 4.4, 3), f: '#FF505A', o: 0.22 });
  for (const q of [-1, 1]) { const x = q * 9 + ox, v = -1 + oy, shut = (e.blink ?? 0) > 0.6 || (e.wink && q === 1);
    if (shut) F.push({ d: `M${n(x - 3.5)} ${n(v)}Q${n(x)} ${n(v + (e.happy || e.wink ? -3.5 : 2.6))} ${n(x + 3.5)} ${n(v)}`, s: '#24121A', w: 1.8 }); else F.push({ d: oval(x, v, 2.8, 3.9), f: '#24121A' }, { d: oval(x + 0.9, v - 1.4, 0.95), f: '#FFFFFF' });
    const b = v - 8.5 - (e.brow ?? 0) * 2; F.push({ d: `M${n(x - 4)} ${n(b - q * 0.6)}L${n(x + 4)} ${n(b + q * 0.6)}`, s: scarf ? '#4A2C20' : darker(hc, 0.1), w: 1.9 }); }
  F.push({ d: `M${n(ox * 1.4 - 0.5)} ${n(2 + oy)}Q${n(ox * 1.5 + 3)} ${n(6 + oy)} ${n(ox * 1.4 - 1)} ${n(6.5 + oy)}`, s: sh, w: 1.7 });
  const mx = ox * 1.1, my = 14.5 + oy, op = e.open ?? 0; if (beard) F.push({ d: oval(mx, my, 8, 3.4 + op * 3), f: darker(skin, 0.12) });
  if (op > 0.12) F.push({ d: `M${n(mx - 6.5)} ${n(my - 1.5)}Q${n(mx)} ${n(my - 3)} ${n(mx + 6.5)} ${n(my - 1.5)}Q${n(mx + 5)} ${n(my + 2 + op * 8)} ${n(mx)} ${n(my + 2 + op * 8)}Q${n(mx - 5)} ${n(my + 2 + op * 8)} ${n(mx - 6.5)} ${n(my - 1.5)}Z`, f: '#5B1220' }, { d: oval(mx, my - 1.2, 4.8, 1.3), f: '#FFFFFF' });
  else { const k = e.smile ?? 0.8; F.push({ d: `M${n(mx - 6)} ${n(my - k * 1.4)}Q${n(mx)} ${n(my + k * 4)} ${n(mx + 6)} ${n(my - k * 1.4)}`, s: '#7A2230', w: 1.9 }); }
  if (FRONT[y.hair]) F.push({ d: FRONT[y.hair], f: hc }); if (y.hair === 'Curls') for (let i = 0; i < 7; i++) { const a = Math.PI * 1.1 + (i / 6) * Math.PI * 0.8; F.push({ d: oval(Math.cos(a) * 17 + ox * 0.3, -9 + Math.sin(a) * 17, 8), f: hc }); }
  if (scarf) F.push({ d: `M-28 2C-31-42 31-42 28 2 30 26 20 38 24 52L-24 52C-20 38-30 26-28 2Z${oval(ox * 0.3, 1, 18.5, 24.5)}`, f: hc, even: true }, { d: 'M-16 30Q4 42 22 24', s: darker(hc, 0.25), w: 1.4 });
  if (y.extra === 'Glasses') F.push(...[-1, 1].map((q): Part => ({ d: box(q * 9 + ox - 6.5, -7 + oy, 13, 12, 4.5), s: '#16161C', w: 1.8 })), { d: `M${n(ox - 2.5)} ${n(-2 + oy)}L${n(ox + 2.5)} ${n(-2 + oy)}`, s: '#16161C', w: 1.8 });
  return { back, body, front: F };
}
