// R190 Admin · Appearance, the one theme manager (owner, 12 Dec). Pure: no React; tested in test/skylineAdmin.test.ts.
// LABELS: every visible name in one place, so the names the owner picks (vibeloop2's names page) drop in by editing this object only.
// SKY: the Skyline colours, copied from mobile/src/theme/skyline.ts (the one token file); the test fails if they drift apart.

export const LABELS = {
  manager: 'Appearance', design: 'Skyline', studio: 'Theme Studio',
  glow: 'Glow', hush: 'Hush', light: 'Light', dark: 'Dark', glass: 'Glass',
} as const;

export type SkyMod = 'glow' | 'hush';
export type SkyMode = 'light' | 'dark' | 'glass';
type Look = { bg: string; surface: string; ink: string; inkSoft: string; line: string; accent: string; grad: readonly [string, string] };

const GLASS_BASE = '#0A0C1E';
const GLOWS: Record<SkyMod, readonly (readonly [string, number, number])[]> = {
  glow: [['#3B82F6', 12, 10], ['#8B5CF6', 92, 38], ['#22D3EE', 28, 96]],
  hush: [['#6366F1', 12, 10], ['#C026D3', 92, 38], ['#3B82F6', 28, 96]],
};
export const SKY: Record<SkyMod, Record<SkyMode, Look>> = {
  glow: {
    light: { bg: '#EAF2FF', surface: '#FFFFFF', ink: '#0E1C44', inkSoft: '#46557F', line: '#CBDAF6', accent: '#2F6BFF', grad: ['#2F6BFF', '#7C5CFF'] },
    dark: { bg: '#0C1638', surface: '#16245A', ink: '#EEF3FF', inkSoft: '#AEBDE8', line: '#2B3F84', accent: '#6FA8FF', grad: ['#6FA8FF', '#A58BFF'] },
    glass: { bg: GLASS_BASE, surface: 'rgba(255,255,255,0.13)', ink: '#FFFFFF', inkSoft: 'rgba(255,255,255,0.80)', line: 'rgba(255,255,255,0.24)', accent: '#D6E4FF', grad: ['#6FA8FF', '#A58BFF'] },
  },
  hush: {
    light: { bg: '#EEEFFB', surface: '#FFFFFF', ink: '#151938', inkSoft: '#4B5078', line: '#D0D1EE', accent: '#5A55E0', grad: ['#5A55E0', '#C04BD6'] },
    dark: { bg: '#0C0E24', surface: '#171A3C', ink: '#ECEDFF', inkSoft: '#AAB0DA', line: '#2D3263', accent: '#9C99FF', grad: ['#9C99FF', '#E08BF0'] },
    glass: { bg: GLASS_BASE, surface: 'rgba(255,255,255,0.13)', ink: '#FFFFFF', inkSoft: 'rgba(255,255,255,0.80)', line: 'rgba(255,255,255,0.24)', accent: '#E4E2FF', grad: ['#9C99FF', '#E08BF0'] },
  },
};

/** The page background for a preview: glass paints its three glows (alpha .35, as in skyline.ts) over the navy base. */
export function previewGround(mod: SkyMod, mode: SkyMode): string {
  if (mode !== 'glass') return SKY[mod][mode].bg;
  const a = (h: string) => `rgba(${parseInt(h.slice(1, 3), 16)},${parseInt(h.slice(3, 5), 16)},${parseInt(h.slice(5, 7), 16)},0.35)`;
  return GLOWS[mod].map(([c, x, y]) => `radial-gradient(45% 45% at ${x}% ${y}%, ${a(c)}, transparent 70%)`).join(', ') + `, ${GLASS_BASE}`;
}

type Base = { features?: Record<string, unknown>; appearance?: { skyline?: { legacyDesigns?: unknown } } } | null | undefined;
/** Theme Studio (and the older designs in it) retires in the same change that turns Skyline ON: Skyline on for everyone in the base
 *  layer AND "keep the older designs" switched off. Until then it stays where it is (owner: no early removal). */
export const themeStudioRetired = (base: Base) => base?.features?.skyline === true && base?.appearance?.skyline?.legacyDesigns === false;
