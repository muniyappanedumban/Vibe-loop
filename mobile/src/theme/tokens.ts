export const C = {
  // Round C/D palette (owner approved 19 Dec): blue, coral, violet, sun on #F3F6FF; no green (money and positive use deep blue).
  // was "Harbor v6" (server preset studio, MASTER_v6 §3): deep navy brand on a cool-grey canvas, white cards,
  // one vivid pink-violet accent (lime slot) for creator energy; money/positive values always use `money`.
  bg: '#F3F6FF',
  surface: '#FFFFFF',
  ink: '#0E1838',
  ink2: '#1A2550',
  inkSoft: '#545B72',   // EM-24-024: 6.7:1 on white, 5.2:1 on the grey chip/card tint #DFE1EC (was #5E667F, 4.4:1 there)
  line: '#E3E8F7',
  violet: '#2F6BFF',
  violetSoft: '#E6ECFF',
  pink: '#6A4DFF',
  pinkSoft: '#EEEAFF',
  tangerine: '#FF6A4D',
  lime: '#FF6A4D',
  mint: '#FFB21E',
  mintSoft: '#FFF3D6',
  danger: '#C80013',   // EM-24-024: white text on it 6.1:1, and 5.1:1 as text on its own pale tint (was #EB0016, 3.9:1 there)
  dangerSoft: '#FFE5E8',
  amber: '#FFB21E',
  white: '#FFFFFF',
  // fixed semantic tokens (not themed): money / positive, the grey track behind segmented pills, status chips
  money: '#1638B8',
  moneySoft: '#E6ECFF',
  track: '#E6ECFF',
  warn: '#875A00',     // 5.5:1 on its pale tint #FFF4D6 (was #9A6700, 4.4:1)
  warnSoft: '#FFF4D6',
  /** Always-dark surface (chips, hero cards with white text). Stays dark in Dark appearance, unlike `ink`. */
  night: '#0B1022',
};
export const PRISM = ['#2F6BFF', '#6A4DFF', '#1638B8'] as const;
/** Glow's vivid creator accent (v7): story rings, the Make button, the Glow side of the switch and the active dock tab. */
export const VIVID = ['#2A62F0', '#6A4DFF'] as const;
/** Neutral dark surface for hero cards (replaces the old purple gradient). */
export const NIGHT_CARD = ['#1638B8', '#0B1022'] as const;
export const NIGHT = ['#1638B8', '#0B1022'] as const;
/** Round D density (owner 19 Dec: "text, padding and spacing too big"): ONE scale for the whole app. fs(n) for a font size, sp(n) for
 *  padding/margin/gap. Change the two numbers here and every screen moves with them (vibeloop6's script moves fixed sizes onto fs/sp). */
export const SCALE = { text: 0.9, space: 0.8 };
/** The smallest letters anywhere (27 Dec): a person must be able to read them, so neither scale goes under it. */
export const TEXT_MIN = 11;
export const fs = (n: number) => Math.max(TEXT_MIN, Math.round(n * SCALE.text * 2) / 2);
export const sp = (n: number) => Math.round(n * SCALE.space);
export const R = { sm: 10, md: 14, lg: 18, pill: 999 };
export const S = { xs: sp(5), sm: sp(10), md: sp(15), lg: sp(20), xl: sp(30), xxl: sp(40) };   // 4, 8, 12, 16, 24, 32
/** Default icon size; EM-04 sizes.icon token can change it (applied before modules load). */
export const ICON = { size: 22 };
export const T = {
  h1: { fontSize: fs(25), fontWeight: '800' as const, letterSpacing: -0.5, color: C.ink },   // 22.5
  h2: { fontSize: fs(22), fontWeight: '800' as const, letterSpacing: -0.3, color: C.ink },   // 20
  h3: { fontSize: fs(17), fontWeight: '700' as const, letterSpacing: -0.1, color: C.ink },   // 15.5
  body: { fontSize: fs(15.5), fontWeight: '400' as const, color: C.ink },                     // 14
  small: { fontSize: fs(14), fontWeight: '400' as const, color: C.inkSoft },                  // 12.5
  tiny: { fontSize: fs(12), fontWeight: '600' as const, color: C.inkSoft, letterSpacing: 0.3 },   // 11
};

/** Text that sits on a surface that stays light in every theme (white sticker cards, light chips, lime): fixed dark ink, never themed. */
export const INK_ON_LIGHT = '#0E1838';

/** Redesign 19 Dec: one size dial for text and spacing that screens set by hand. vibeloop2 owns the number;
 *  1 means no change. scripts/sizeSweep.py points hard-coded fontSize/padding at vfs()/vsp(). */
export const SIZE_SCALE = { text: 0.9, space: 0.85 };
export const vfs = (n: number) => Math.max(TEXT_MIN, Math.round(n * SIZE_SCALE.text * 2) / 2);
export const vsp = (n: number) => Math.round(n * SIZE_SCALE.space);

/** Owner 19 Dec night, the compact look (.coord/REDESIGN_19DEC.md last section): one place for card padding, row gaps, list rows,
 *  the post/video action row, line icons and the counts beside them. Used only where features.lookCompact is on (one switch, OFF). */
export const LOOK = { page: '#F6F4FF', shadowOpacity: 0.05, cardPad: 12, rowGap: 8, listRow: 56, actionRow: 38, icon: 24, count: 12, cardRadius: 18, border: 1 } as const;

/** A tap target of at least 44 by 44 (owner 20 Dec: small taps on the phone). */
export const TAP44 = { minHeight: 44, minWidth: 44, alignItems: 'center', justifyContent: 'center' } as const;
