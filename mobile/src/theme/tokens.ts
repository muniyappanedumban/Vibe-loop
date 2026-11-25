export const C = {
  // "Harbor" (server preset studio): navy-blue brand on a cool grey canvas, white cards, green accent.
  bg: '#F3F5FA',
  surface: '#FFFFFF',
  ink: '#0E1838',
  ink2: '#1A2550',
  inkSoft: '#69718C',
  line: '#E2E6F0',
  violet: '#2541B2',
  violetSoft: '#E7ECFA',
  pink: '#1B2F86',
  pinkSoft: '#E6EAF7',
  tangerine: '#0F1D57',
  lime: '#2FB67C',
  mint: '#2BD9A8',
  mintSoft: '#DDF8EF',
  danger: '#FF4D5E',
  dangerSoft: '#FFE5E8',
  amber: '#FFC23D',
  white: '#FFFFFF',
};
export const PRISM = ['#2541B2', '#1B2F86', '#0F1D57'] as const;
/** Neutral dark surface for hero cards (replaces the old purple gradient). */
export const NIGHT_CARD = ['#2541B2', '#0F1D57'] as const;
export const NIGHT = ['#1B2F86', '#0E1838'] as const;
export const R = { sm: 10, md: 16, lg: 22, pill: 999 };
export const S = { xs: 4, sm: 8, md: 12, lg: 16, xl: 24, xxl: 32 };
export const T = {
  h1: { fontSize: 28, fontWeight: '700' as const, letterSpacing: -0.4, color: C.ink },
  h2: { fontSize: 21, fontWeight: '700' as const, letterSpacing: -0.2, color: C.ink },
  h3: { fontSize: 16, fontWeight: '600' as const, letterSpacing: -0.1, color: C.ink },
  body: { fontSize: 15, fontWeight: '400' as const, color: C.ink },
  small: { fontSize: 13, fontWeight: '400' as const, color: C.inkSoft },
  tiny: { fontSize: 11, fontWeight: '600' as const, color: C.inkSoft, letterSpacing: 0.4 },
};
