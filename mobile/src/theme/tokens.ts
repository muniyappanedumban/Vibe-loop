export const C = {
  // "Harbor v6" (server preset studio, MASTER_v6 §3): deep navy brand on a cool-grey canvas, white cards,
  // one vivid pink-violet accent (lime slot) for creator energy; money/positive values always use `money`.
  bg: '#F3F4F8',
  surface: '#FFFFFF',
  ink: '#0E1838',
  ink2: '#1A2550',
  inkSoft: '#545B72',   // EM-24-024: 6.7:1 on white, 5.2:1 on the grey chip/card tint #DFE1EC (was #5E667F, 4.4:1 there)
  line: '#E2E6F0',
  violet: '#1B2A7A',
  violetSoft: '#E6E9F5',
  pink: '#3A3FB8',
  pinkSoft: '#E9EAFA',
  tangerine: '#111A55',
  lime: '#E5488A',
  mint: '#2BD9A8',
  mintSoft: '#DDF8EF',
  danger: '#C80013',   // EM-24-024: white text on it 6.1:1, and 5.1:1 as text on its own pale tint (was #EB0016, 3.9:1 there)
  dangerSoft: '#FFE5E8',
  amber: '#FFC23D',
  white: '#FFFFFF',
  // fixed semantic tokens (not themed): money / positive, the grey track behind segmented pills, status chips
  money: '#0E7A4F',
  moneySoft: '#E3F4EC',
  track: '#E8EAF1',
  warn: '#875A00',     // 5.5:1 on its pale tint #FFF4D6 (was #9A6700, 4.4:1)
  warnSoft: '#FFF4D6',
  /** Always-dark surface (chips, hero cards with white text). Stays dark in Dark appearance, unlike `ink`. */
  night: '#0E1838',
};
export const PRISM = ['#1B2A7A', '#3A3FB8', '#111A55'] as const;
/** Glow's vivid creator accent (v7): story rings, the Make button, the Glow side of the switch and the active dock tab. */
export const VIVID = ['#E5488A', '#7B4DFF'] as const;
/** Neutral dark surface for hero cards (replaces the old purple gradient). */
export const NIGHT_CARD = ['#24339A', '#111A55'] as const;
export const NIGHT = ['#1B2A7A', '#0E1838'] as const;
export const R = { sm: 10, md: 16, lg: 22, pill: 999 };
export const S = { xs: 4, sm: 8, md: 12, lg: 16, xl: 24, xxl: 32 };
/** Default icon size; EM-04 sizes.icon token can change it (applied before modules load). */
export const ICON = { size: 22 };
export const T = {
  h1: { fontSize: 28, fontWeight: '700' as const, letterSpacing: -0.4, color: C.ink },
  h2: { fontSize: 21, fontWeight: '700' as const, letterSpacing: -0.2, color: C.ink },
  h3: { fontSize: 16, fontWeight: '600' as const, letterSpacing: -0.1, color: C.ink },
  body: { fontSize: 15, fontWeight: '400' as const, color: C.ink },
  small: { fontSize: 13, fontWeight: '400' as const, color: C.inkSoft },
  tiny: { fontSize: 11, fontWeight: '600' as const, color: C.inkSoft, letterSpacing: 0.4 },
};

/** Text that sits on a surface that stays light in every theme (white sticker cards, light chips, lime): fixed dark ink, never themed. */
export const INK_ON_LIGHT = '#0E1838';
