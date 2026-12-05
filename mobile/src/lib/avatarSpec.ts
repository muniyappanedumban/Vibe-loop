/** R164 avatar maker (tab vibeloop6): the parts the server can draw (backend/app/avatar_maker.py). Pure: test/avatarSpec.test.ts. */
export type AvatarSpec = { skin: number; hair: 'none' | 'short' | 'long' | 'bun' | 'curly'; hairColour: number; eyes: 'dots' | 'smile' | 'wide'; mouth: 'smile' | 'flat' | 'grin'; extra: 'none' | 'glasses' | 'bindi' | 'beard'; bg: number };
export const START: AvatarSpec = { skin: 0, hair: 'short', hairColour: 0, eyes: 'dots', mouth: 'smile', extra: 'none', bg: 0 };
export const SKIN = ['#F6D7C3', '#EBC0A0', '#D9A07A', '#B97E56', '#8D5B3B', '#5E3A25'];
export const HAIR = ['#1B1B1B', '#4A2F1D', '#7A4B2A', '#B8863B', '#9C9C9C', '#6D28D9'];
export const BG = ['#173B66', '#0E7C86', '#6D28D9', '#E5484D', '#FFB020', '#2FB67C'];
export const CHOICES = {
  hair: [['none', 'No hair'], ['short', 'Short'], ['long', 'Long'], ['bun', 'Bun'], ['curly', 'Curly']],
  eyes: [['dots', 'Dots'], ['smile', 'Smiling'], ['wide', 'Wide']],
  mouth: [['smile', 'Smile'], ['flat', 'Calm'], ['grin', 'Grin']],
  extra: [['none', 'Nothing'], ['glasses', 'Glasses'], ['bindi', 'Bindi'], ['beard', 'Beard']],
} as const;
/** A random but valid spec, for "Surprise me". r: a number in [0, 1) per call. */
export function surprise(r: () => number): AvatarSpec {
  const one = <T,>(xs: readonly T[]) => xs[Math.min(xs.length - 1, Math.floor(r() * xs.length))];
  return { skin: Math.floor(r() * SKIN.length) % SKIN.length, hairColour: Math.floor(r() * HAIR.length) % HAIR.length, bg: Math.floor(r() * BG.length) % BG.length,
    hair: one(CHOICES.hair)[0], eyes: one(CHOICES.eyes)[0], mouth: one(CHOICES.mouth)[0], extra: one(CHOICES.extra)[0] } as AvatarSpec;
}
