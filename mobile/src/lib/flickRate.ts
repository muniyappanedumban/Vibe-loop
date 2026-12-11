// Flick playback speed (owner, 7 Dec): the viewer sees the speed the video really plays at, and a pick is the viewer's own.
// `picked` is the viewer's choice for this Flick (null = follow the post). `creator` is the speed the post was made at.
// Pure: no React, no player.
export const CHIP_RATES = [1, 1.5, 2, 0.5] as const;

/** The speed the video plays at: the viewer's pick if there is one (1× is a real pick), else the post's own speed. */
export const playRate = (picked: number | null | undefined, creator: number | null | undefined): number =>
  picked != null ? picked : creator && creator > 0 ? creator : 1;

/** The next chip value after `current` (the speed on screen now). Unknown values start the cycle again at 1×. */
export const nextChipRate = (current: number): number => {
  const i = (CHIP_RATES as readonly number[]).indexOf(current);
  return CHIP_RATES[(i + 1) % CHIP_RATES.length];
};

/** A label for a speed, as the viewer reads it: 1× for normal, 0.5× for slowed, 2× for sped up. */
export const rateLabel = (r: number): string => `${Number(r.toFixed(2))}×`;
