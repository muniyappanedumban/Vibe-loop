// Live engines of the festivals, birthdays, pets and the family: the rules of their pages. Pure (test/live27.home.test.ts): no network, no words of its own.
/** The drawings of the festival catalogue that belong to colour and to kites; the same lists as in backend/app/live27/home.py (tests/test_live27_home.py compares them). The server decides again. */
export const COLOURS = ['page:powder', 'powder', 'page:bluedust', 'page:moondance'];
export const KITES = ['page:kites', 'kites', 'page:tilsun', 'page:nightkites'];
export const fits = (f: { scene?: string } | null | undefined, list: string[]): boolean => !!f?.scene && list.includes(f.scene);
export type Kite = { x: number; y: number; w: number; n: number; c: number };
const share = (v: number) => Number.isFinite(v) && v >= 0 && v <= 1, small = (v: number) => Number.isInteger(v) && v >= 0 && v <= 99;
const kite = (x: number, y: number, w: number, n: number, c: number): Kite | null => (share(x) && share(y) && share(w) && small(n) && small(c) && c < 3 ? { x, y, w, n, c } : null);
/** What the page says about my own kite: "x,y,wear,cuts,colour". */
export function kiteOf(v: unknown): Kite | null { if (typeof v !== 'string') return null; const p = v.split(','); return p.length === 5 && p.every(q => q !== '') ? kite(+p[0], +p[1], +p[2], +p[3], +p[4]) : null; }
/** What arrived from the friend's phone. */
export const kiteFrom = (e: any): Kite | null => kite(Number(e?.x), Number(e?.y), Number(e?.w), Number(e?.n), Number(e?.c));
/** How loud one small piece of sound is, 0 to 1. A quiet room is 0, a breath at the microphone is near 1. The piece itself is not kept. */
export function breath(x: ArrayLike<number>): number { let s = 0; for (let i = 0; i < x.length; i++) s += x[i] * x[i]; const r = Math.sqrt(s / Math.max(1, x.length)); return Number.isFinite(r) ? Math.max(0, Math.min(1, (r - 0.05) / 0.2)) : 0; }
/** A wish as it goes to the server, and what is wrong with it. The server looks again and knows more. */
export function wishOf(s: string): { w: string; wrong: '' | 'empty' | 'signs' } { const w = s.replace(/\s+/g, ' ').trim().slice(0, 16); return { w, wrong: !w ? 'empty' : /[\d@/#]/.test(w) ? 'signs' : '' }; }
/** The kind of a pet in Pet Corner as one of the choices of the page. */
export const petKind = (species: string): string => ({ dog: 'Dog', cat: 'Cat', bird: 'Bird', rabbit: 'Rabbit' } as Record<string, string>)[species] ?? 'Other pet';
export const firstName = (s: string | undefined, n = 12): string => (s ?? '').trim().split(/\s+/)[0]?.slice(0, n) ?? '';
type Shown = { id: string; name: string; me: boolean; state: string; shows: Record<string, any> };
/** The photos others of my family hung and share with me. */
export const hung = (members: Shown[] | undefined): { id: string; name: string; url: string; words: string }[] => (members ?? []).filter(m => !m.me && m.state === 'yes' && typeof m.shows?.photo?.url === 'string').map(m => ({ id: m.id, name: m.name, url: m.shows.photo.url, words: String(m.shows.photo.words ?? '').slice(0, 18) }));
