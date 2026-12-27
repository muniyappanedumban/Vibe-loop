/* The New filters table's helpers (admin, 27 Dec): a swatch drawn by the same numbers the phone uses, and one note per group. */
import type { CSSProperties } from 'react';

/** What each group of colour looks is for; an unknown group gets no words. */
export const GROUP_WORDS: Record<string, string> = {
  Studio: 'Clean, even skin and soft light, for portraits', Cinema: 'Film grades with deeper shadows', Everyday: 'Light touches for any photo',
  Warm: 'Golden and sunset tones', Cool: 'Blue and green tones', Film: 'Old film stock and faded prints', Mono: 'Black and white',
  Night: 'City lights and low light', Festival: 'Bright colours for the festivals', Food: 'Richer plates', Travel: 'Skies, water and hills',
  Effects: 'Bolder changes to the whole picture', Poster: 'Film-poster grades: warm skies, teal shadows, dust and grain (owner 27 Dec)', Modern: 'Photo filters that redraw the picture on the phone',
  Light: 'Photo filters that change the light and the focus', 'Film and print': 'Photo filters that make a print or a film still',
  'Drawn by hand': 'Photo filters that redraw the photo as a sketch or a painting', 'Bent worlds': 'Photo filters that bend and mirror the picture (starts off)',
};

/** The sample strip: a sunlit scene drawn with the look's own colour numbers, and its wash laid over it. */
export function swatchStyle(css: string, wash: string): { base: CSSProperties; over: CSSProperties | null } {
  const base: CSSProperties = { width: 44, height: 28, borderRadius: 6, position: 'relative', overflow: 'hidden', display: 'inline-block', verticalAlign: 'middle',
    background: 'linear-gradient(135deg, #f6c56a 0%, #e8865a 35%, #5b8fd9 70%, #1f2a44 100%)', filter: css && css !== 'none' ? css : undefined };
  const first = wash.split('+').map(w => w.trim()).filter(Boolean)[0];
  if (!first) return { base, over: null };
  const [color, a, blend] = first.split('@');
  const alpha = Number(a); if (!/^#[0-9a-fA-F]{3,8}$/.test(color) || !Number.isFinite(alpha) || alpha <= 0) return { base, over: null };
  return { base, over: { position: 'absolute', inset: 0, background: color, opacity: Math.min(1, alpha), mixBlendMode: (blend || 'multiply') as CSSProperties['mixBlendMode'] } };
}

export type GroupNote = { name: string; on: boolean; count: number; onCount: number; words: string };
/** One line per group: how many looks it holds, how many are on, and what the group is for. */
export function groupNotes(looks: { cat: string; on: boolean }[], cats: { name: string; on: boolean }[]): GroupNote[] {
  return cats.map(c => { const mine = looks.filter(x => x.cat === c.name); return { name: c.name, on: c.on, count: mine.length, onCount: mine.filter(x => x.on).length, words: GROUP_WORDS[c.name] ?? '' }; });
}
