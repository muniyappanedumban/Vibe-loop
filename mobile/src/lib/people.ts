// People in what one makes (features.avatarUse, OFF; server app/avatar_use.py): one's own avatar ("mine") and our drawn people. Pure (test/avatarUse.test.ts): the types, the face of a moment, reading times and the falling shapes.
// The server draws the film; the numbers here are the same as its own, so the page shows what the film will be.
import type { Clothes, Ground } from './myAvatar';
import type { Item } from './studioEdit';
import type { Part } from './moods';

export type Place = 'films' | 'clips' | 'stickers' | 'stories' | 'pictures';
export type Pose = 'plain' | 'talk' | 'blink' | 'laugh'; export const POSES: Pose[] = ['plain', 'talk', 'blink', 'laugh'];
export type Pics = Partial<Record<Pose, string>>;
export type Ours = { id: string; name: string; alt: string; ratio: number; pics: Record<Pose, string>; wears: string[] };
export type Thing = { id: string; name: string; festival: string[]; parts: Part[] };
/** at: which avatar it is; allowed: the yes was given once; stale: it was changed since the pictures were made; waiting: they are still being checked. */
export type MineToo = { have: boolean; at: number | null; allowed: boolean; stale: boolean; waiting: boolean; ratio: number; sets: Record<string, { at: number; waiting: boolean } & Pics> };
export type People = { items: Ours[]; mine: MineToo | null; clothes: Clothes[]; grounds: Ground[]; things: Thing[]; most: number; fallMost: number };
export type Who = { who: string; wear: string };
export type FallKind = 'petals' | 'stars' | 'rain' | 'confetti' | 'diyas'; export const FALL_KINDS: FallKind[] = ['petals', 'stars', 'rain', 'confetti', 'diyas'];
export type FallLook = { what: FallKind; colours: string[]; many: number };

/** The pictures of a chosen person: null when that person, or that dress, is not there. */
export function picsOf(p: People | null | undefined, who: string, wear = ''): { pics: Pics; ratio: number; name: string; /** the dress over all four pictures (our people) */ over?: string } | null {
  if (!p) return null; if (who !== 'mine') { const x = p.items.find(i => i.id === who); return x ? { pics: x.pics, ratio: x.ratio, name: x.name, ...(wear && x.wears.includes(wear) ? { over: x.pics.plain.replace(/\.webp$/, `-wear-${wear}.webp`) } : {}) } : null; }
  const s = p.mine?.have ? p.mine.sets[wear] : undefined; return s?.plain ? { pics: s, ratio: p.mine!.ratio, name: '' } : null;
}
/** What has to happen before the own avatar can be used in these clothes: make it, say yes and draw it, wait for the check, or nothing. */
export const nextFor = (m: MineToo | null | undefined, wear = ''): 'none' | 'make' | 'draw' | 'wait' | 'ready' => (!m ? 'none' : !m.have ? 'make' : m.stale || !m.sets[wear] ? 'draw' : m.sets[wear].waiting ? 'wait' : 'ready');

/** The face at a moment: a blink of a fifth of a second about every 3.5 s, and while somebody talks an open mouth on and off. A sign that somebody speaks, not the sounds; the film itself follows the loudness. */
export function faceNow(t: number, talking: boolean, still = false, rest: Pose = 'plain'): Pose {
  if (still) return rest; const k = Math.floor(t * 10 + 1e-6); if (k % 35 >= 33) return 'blink';
  return talking && (Math.imul(Math.floor(k / 2) + 1, 0x9e3779b1) >>> 28) > 6 ? 'talk' : rest;
}
export const isPerson = (i: Item) => i.layer?.kind === 'person', isFall = (i: Item) => i.layer?.kind === 'fall';
/** Whose voice is it? The one it was given to; without that the first person who talks. */
export function talks(i: Item, people: Item[], voices: Item[], t: number): boolean {
  if (i.layer?.act === 'still') return false; const first = people.find(x => x.layer?.act !== 'still')?.id;
  return voices.some(v => t >= v.at && t < v.until && (people.some(x => x.id === v.by) ? v.by === i.id : first === i.id));
}

const MOST = 240;
/** A full stop after these ends no sentence: the same list as studio_voice.SHORT. */
const SHORT = new Set('rs dr mr mrs ms no nos st prof smt sri shri vs रु रू डॉ प्रो ரூ திரு திருமதி டாக்டர்'.split(' '));
/** Where a sentence ends: not inside a price or a name, and not before a small letter (studio_voice._ends). */
function ends(text: string): string[] {
  const out: string[] = [];
  for (const line of text.split(/\n+/)) { let a = 0; for (const m of line.matchAll(/[.!?।॥؟۔]\s+/g)) {
    if (m[0][0] === '.') { const w = line.slice(a, m.index).split(/\s/).pop()!.replace(/^[("'“‘]+/, ''); if (SHORT.has(w.toLowerCase()) || /^[A-Z]$/.test(w) || /^[a-z]/.test(line.slice(m.index + m[0].length))) continue; }
    out.push(line.slice(a, m.index + 1)); a = m.index + m[0].length; } out.push(line.slice(a)); }
  return out;
}
/** Sentences, none longer than one go: the same rule as studio_voice.cut (both are tested with backend/tests/voice_sentences.json). */
export function sentences(text: string): string[] {
  const out: string[] = [];
  for (const raw of ends(text)) {
    let s = raw.trim().split(/\s+/).join(' ');
    while (s.length > MOST) { const a = s.slice(0, MOST), c = Math.max(...[', ', '; ', '، '].map(x => { const k = a.lastIndexOf(x); return k >= 40 ? k : -1; })), k = c > 0 ? c + 1 : a.lastIndexOf(' ') > 0 ? a.lastIndexOf(' ') : MOST; out.push(s.slice(0, k).trim()); s = s.slice(k).trim(); }
    if (s) out.push(s);
  }
  return out;
}
export type Line = { at: number; until: number; text: string; turn?: number };
const r2 = (x: number) => Math.round(x * 100) / 100;
/** Captions for words nobody reads aloud: as long as one needs to read them (studio_voice.quiet). */
export function quietLines(text: string, at = 0): Line[] { const out: Line[] = []; for (const s of sentences(text)) { const n = r2(Math.max(1.6, 0.38 * s.split(' ').length)); out.push({ at: r2(at), until: r2(at + n), text: s }); at += n; } return out; }

/** Where the falling shapes stand after `t` seconds, 0 to 1 across and down; the same places and speed as in the film (studio_person.places). */
export const fallAt = (n: number, t: number): { x: number; y: number }[] => Array.from({ length: n }, (_, i) => ({ x: ((i + 1) * 0.569840291) % 1, y: (((i + 1) * 0.7548776662) % 1 + Math.max(0, t) * FALL_SPEED) % 1 }));
export const FALL_SPEED = 1 / 8;
