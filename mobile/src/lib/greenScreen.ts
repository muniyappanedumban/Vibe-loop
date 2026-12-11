// Green screen (features.greenScreen, strict OFF): pure helpers, tested in test/greenScreen.test.ts.
export const greenScreenOn = (features: unknown) => (features as Record<string, unknown>)?.greenScreen === true;
export const KEYS = ['green', 'blue'] as const;
export const STRENGTHS = [2, 4, 6, 8, 10] as const;

// Slow Magic (features.slowMagic, strict OFF): one part of the clip in slow motion.
export const slowMagicOn = (features: unknown) => (features as Record<string, unknown>)?.slowMagic === true;
export const FACTORS = [0.5, 0.25, 1.5, 2] as const;   // L1108: faster too
/** The span the server accepts (0.3 to 10 s), or a reason in plain words. */
export function slowSpan(start: string, end: string): { start: number; end: number } | string {
  const s = Number(start.replace(',', '.')), e = Number(end.replace(',', '.'));
  if (!Number.isFinite(s) || !Number.isFinite(e) || s < 0 || e <= 0) return 'Write the seconds as numbers, like 2 and 4.5';
  if (e - s < 0.3) return 'The end must be at least 0.3 seconds after the start';
  if (e - s > 10) return 'Slow down at most 10 seconds';
  return { start: s, end: e };
}
