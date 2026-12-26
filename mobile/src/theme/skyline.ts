// R190 Skyline: the ONE shared token file (owner GO, 11 Dec; picks = choice 1 everywhere). Every lane restyles from here;
// nobody writes their own colours, type, spacing, radius or glass. Values are taken from the approved preview
// (claude.ai artifact QVG21iKmnKXRXBC6BCXGGi: Glow, Hush in light / dark / glass). No green anywhere (owner).
// Glow: sky blue + indigo-violet. Hush: indigo + orchid ("a little different", owner). Glass: white frosted panels over a
// dark navy ground lit by three soft colour glows, blur 20.
// Shown only while features.skyline is ON (default OFF). With it OFF nothing here is read and the app looks as today.
// Pure: no React. useSkyline() (skylineHooks.ts) picks the mode for the person; screens take tokens from it.

import { festColors, type Festival } from './festivalLook';
import { ANEK_WEB, lettersOn } from './skylineFace';
export type SkyModule = 'glow' | 'hush';
export type SkyMode = 'light' | 'dark' | 'glass';

export type SkyColors = {
  /** the screen ground (glass: the base under the glows) */ bg: string;
  /** cards, sheets, bars */ surface: string;
  /** chips, inputs, quiet fills */ surface2: string;
  /** main text */ ink: string;
  /** secondary text, icons at rest */ inkSoft: string;
  /** hairlines and borders */ line: string;
  /** the module's accent: links, active tab, focus */ accent: string;
  /** the second accent, paired with accent in the brand gradient */ accent2: string;
  /** text and icons on the accent / gradient */ onAccent: string;
  /** brand gradient, 135deg: primary buttons, the raised centre tab, selected states */ gradient: readonly [string, string];
  /** danger stays red (not part of the brand palette) */ danger: string;
  /** warning / story ring warm tones (orange to pink to violet), never green */ warm: readonly [string, string, string];
  /** today's festival lends the colours (festivalLooks, OFF) */ fest?: boolean;
  /** LoopVib look only (features.loopLook): the filled blue of buttons, chosen chips and switches, the words on it, and the edge of an empty switch or field. Read them with mainOf(). */ main?: string; onMain?: string; edge?: string;
};

export type SkyGlass = {
  /** the glows painted over bg: [colour, x%, y%, reach%] */ glows: readonly (readonly [string, number, number, number])[];
  /** panel fill and the stronger fill for chips / pressed */ fill: string; fillStrong: string;
  /** panel border */ line: string;
  /** secondary text on glass */ inkSoft: string;
  /** backdrop blur radius (px) */ blur: number;
  /** how strong the glows are painted (0-1): 0.35 keeps text on a frosted panel at 4.5:1 over the brightest glow (checked) */ alpha: number;
  /** the accent on glass: a light tint, readable on the frosted panel (the module's darker accent fails there) */ accent: string;
};

const WARM = ['#FFB21E', '#FF6A4D', '#6A4DFF'] as const;   // round C/D: sun, coral, violet
const DANGER_LIGHT = '#C80013', DANGER_DARK = '#FF6B7A';

// Round C/D (owner approved 19 Dec, "DESIGN APPROVED"): blue #2F6BFF, coral #FF6A4D, violet #6A4DFF, sun #FFB21E, ink #0E1838,
// light ground #F3F6FF, night #0B1022. Owner 19 Dec: blue-based, not the coral-to-violet look of another app; coral and sun are small accents only. Glow is blue to violet; Hush is violet to blue. Contrast kept at 4.5:1 for text.
const GLOW: Record<'light' | 'dark', SkyColors> = {
  light: { bg: '#F3F6FF', surface: '#FFFFFF', surface2: '#E6ECFF', ink: '#0E1838', inkSoft: '#4A557E', line: '#E3E8F7',
    accent: '#2F6BFF', accent2: '#6A4DFF', onAccent: '#FFFFFF', gradient: ['#2F6BFF', '#6A4DFF'], danger: DANGER_LIGHT, warm: WARM },
  dark: { bg: '#0B1022', surface: '#151C36', surface2: '#1D2647', ink: '#EEF2FF', inkSoft: '#9AA6D1', line: '#232C50',
    accent: '#7FA2FF', accent2: '#A38FFF', onAccent: '#0B1022', gradient: ['#5A8BFF', '#8A72FF'], danger: DANGER_DARK, warm: WARM },
};

const HUSH: Record<'light' | 'dark', SkyColors> = {
  light: { bg: '#F2F0FF', surface: '#FFFFFF', surface2: '#E7E2FF', ink: '#130F33', inkSoft: '#4E4A78', line: '#DDD7F7',
    accent: '#6A4DFF', accent2: '#2F6BFF', onAccent: '#FFFFFF', gradient: ['#6A4DFF', '#2F6BFF'], danger: DANGER_LIGHT, warm: WARM },
  dark: { bg: '#0B0820', surface: '#17123A', surface2: '#221B52', ink: '#EEEBFF', inkSoft: '#ABA4DA', line: '#2E2766',
    accent: '#A38FFF', accent2: '#7FA2FF', onAccent: '#0B0820', gradient: ['#8A72FF', '#5A8BFF'], danger: DANGER_DARK, warm: WARM },
};

const GLASS_BASE = '#0A0C1E';
const GLASS: Record<SkyModule, SkyGlass> = {
  glow: { glows: [['#2F6BFF', 12, 10, 42], ['#6A4DFF', 92, 38, 40], ['#FF6A4D', 28, 96, 46]],
    fill: 'rgba(255,255,255,0.13)', fillStrong: 'rgba(255,255,255,0.16)', line: 'rgba(255,255,255,0.24)', inkSoft: 'rgba(255,255,255,0.80)', blur: 20, alpha: 0.35, accent: '#D6E4FF' },
  hush: { glows: [['#6A4DFF', 12, 10, 42], ['#2F6BFF', 92, 38, 40], ['#22145E', 28, 96, 46]],
    fill: 'rgba(255,255,255,0.13)', fillStrong: 'rgba(255,255,255,0.16)', line: 'rgba(255,255,255,0.24)', inkSoft: 'rgba(255,255,255,0.80)', blur: 20, alpha: 0.35, accent: '#E4E2FF' },
};

let FEST: Record<SkyModule, Festival | null> | null = null;
/** Today's festival for each side, or none (theme/festivalWear.ts). Every screen reads its colours here, so this is the only place that changes. */
export const setFestival = (f: typeof FEST) => { FEST = f; };
// The LoopVib look (owner's package, step 56; features.loopLook, OFF): the values of its tokens.json, one set for both sides. In dark a filled button is the
// lighter blue with dark words: one word colour has to read on the accent and on the button (4.5:1 on both).
// 27 Dec (newest pattern): `main` is the filled blue in every mode, with white words (4.82:1). The shared parts take it through mainOf(); a page that still
// draws gradient + onAccent itself keeps a pair that reads.
const LOOP: Record<'light' | 'dark', SkyColors> = {
  light: { bg: '#F7F8FC', surface: '#FFFFFF', surface2: '#ECEFF8', ink: '#0A0F1E', inkSoft: '#4A5268', line: '#E2E6F1',
    accent: '#1A4FE0', accent2: '#2F6BFF', onAccent: '#FFFFFF', gradient: ['#2A66FA', '#2A66FA'], danger: '#B3202E', warm: ['#FFB21E', '#E0592A', '#8F3FD1'], main: '#2A66FA', onMain: '#FFFFFF', edge: '#7B86A3' },
  dark: { bg: '#05070D', surface: '#10141F', surface2: '#1A2030', ink: '#F5F7FF', inkSoft: '#A9B3CC', line: '#222A3D',
    accent: '#8FB0FF', accent2: '#5B8CFF', onAccent: '#05070D', gradient: ['#5B8CFF', '#5B8CFF'], danger: '#FF9EA6', warm: ['#FFB21E', '#EF7446', '#B36BF0'], main: '#2A66FA', onMain: '#FFFFFF', edge: '#7484AB' },
};
const LOOP_GLASS_BASE = '#0A1030';
const LOOP_GLASS: SkyGlass = { glows: [['#2F6BFF', 8, 4, 48], ['#B3541E', 98, 16, 40], ['#1D49C9', 84, 100, 60], ['#7A2A6A', 6, 92, 46]],
  fill: 'rgba(20,28,66,0.58)', fillStrong: 'rgba(255,255,255,0.12)', line: 'rgba(255,255,255,0.16)', inkSoft: '#D9E1FB', blur: 20, alpha: 0.35, accent: '#C9D8FF' };
let loop = false;

/** Colours for one module in one mode. Glass keeps the dark accents and reads white text on the frosted panels. */
export function skyColors(m: SkyModule, mode: SkyMode): SkyColors {
  const own = (loop ? LOOP : m === 'glow' ? GLOW : HUSH)[mode === 'light' ? 'light' : 'dark'], f = FEST?.[m]; const base: SkyColors = f ? { ...own, ...festColors(f, mode !== 'light', m === 'hush'), fest: true, main: undefined, onMain: undefined, edge: undefined } : own;
  if (mode !== 'glass') return base;
  const g = skyGlass(m);
  return { ...base, bg: loop ? LOOP_GLASS_BASE : GLASS_BASE, surface: g.fill, surface2: g.fillStrong, ink: '#FFFFFF', inkSoft: g.inkSoft, line: g.line, accent: g.accent, ...(base.main ? { edge: '#A9B9EE' } : null) };   // buttons keep the gradient + onAccent
}
/** What a filled button, a chosen chip and a switch that is on wear: the pattern's blue with white words in the LoopVib look, else the module's own gradient and accent. */
export const mainOf = (c: SkyColors) => c.main && c.onMain ? { grad: [c.main, c.main] as readonly [string, string], fill: c.main, ink: c.onMain, loop: true } : { grad: c.gradient, fill: c.accent, ink: c.onAccent, loop: false };
/** The chosen one of a row of tabs: in the light LoopVib look a white pill with blue words, in dark and glass the filled blue. */
export const pickOf = (c: SkyColors, mode: SkyMode) => c.main && mode === 'light' ? { grad: ['#FFFFFF', '#FFFFFF'] as readonly [string, string], ink: c.accent } : mainOf(c);
/** A box to type in, in the LoopVib look: no fill, a clear edge, a thicker blue one while typing (the box keeps its size). null = the module's own box. */
export const boxOf = (c: SkyColors, focus: boolean) => c.main ? { backgroundColor: 'transparent', borderColor: focus ? c.accent : c.edge, borderWidth: focus ? 2.5 : 1.5, margin: focus ? 0 : 1 } : null;
/** The LoopVib look is on (set once at start-up, wearLook). */
export const loopWorn = () => loop;
export const skyGlass = (m: SkyModule): SkyGlass => (loop ? LOOP_GLASS : GLASS[m]);

/** Type: Manrope for headings, Plus Jakarta Sans for everything else (the preview's two families). Sizes from the preview. */
export const SKY_FONT = { heading: 'Manrope', body: 'PlusJakartaSans', headingWeb: "'Manrope', sans-serif", bodyWeb: "'Plus Jakarta Sans', sans-serif" } as const;
/** The fontFamily to set, or undefined: the phone's own font. On iOS and Android the two families need their files loaded first
 *  (an unknown family warns on iOS), so until `loaded` is true they are left unset; the web has them from the CSS stack. */
export function skyFontFamily(kind: 'heading' | 'body', os: string, loaded: boolean): string | undefined {
  if (lettersOn()) return os === 'web' ? ANEK_WEB : kind === 'heading' ? 'Anek-Bold' : 'Anek';
  if (os === 'web') return kind === 'heading' ? SKY_FONT.headingWeb : SKY_FONT.bodyWeb;
  return loaded ? (kind === 'heading' ? SKY_FONT.heading : SKY_FONT.body) : undefined;
}
// Line height is at least 1.45x the size so Devanagari/Tamil marks are not clipped on Android (vibeloop9 audit 12 Dec).
export const SKY_TYPE = {
  display: { fontSize: 24, lineHeight: 33, fontWeight: '800' as const },
  title: { fontSize: 20, lineHeight: 28, fontWeight: '800' as const },
  h3: { fontSize: 16, lineHeight: 23, fontWeight: '700' as const },
  body: { fontSize: 14, lineHeight: 20, fontWeight: '500' as const },
  bodySm: { fontSize: 13, lineHeight: 19, fontWeight: '500' as const },
  label: { fontSize: 12.5, lineHeight: 18, fontWeight: '600' as const },
  small: { fontSize: 11.5, lineHeight: 17, fontWeight: '500' as const },
  tiny: { fontSize: 10.5, lineHeight: 15, fontWeight: '600' as const },
  micro: { fontSize: 10, lineHeight: 15, fontWeight: '600' as const },
} as const;

/** Spacing steps used by the preview. */
export const SKY_SPACE = { xxs: 2, xs: 4, s: 6, sm: 8, m: 8, md: 10, l: 12, xl: 16, xxl: 20 } as const;   // round D: tighter (owner 19 Dec)
/** Corner radii by role. */
export const SKY_RADIUS = { chip: 10, input: 12, card: 14, sheet: 20, tile: 16, hero: 22, screen: 40, pill: 999 } as const;
const LOOP_RADIUS = { chip: 10, input: 16, card: 20, sheet: 30, tile: 20, hero: 26, screen: 40, pill: 999 }, OLD_RADIUS = { ...SKY_RADIUS };
/** Puts the LoopVib colours and corners on, or takes them off. Once at start-up, before a screen builds its styles. */
export function wearLook(on: boolean) { loop = on; Object.assign(SKY_RADIUS, on ? LOOP_RADIUS : OLD_RADIUS); }
/** Shadows (light mode; dark and glass use none, the border carries the edge). */
export const SKY_SHADOW = {
  card: { shadowColor: '#14286E', shadowOpacity: 0.08, shadowRadius: 18, shadowOffset: { width: 0, height: 6 }, elevation: 3 },
  cta: { shadowColor: '#2F6BFF', shadowOpacity: 0.45, shadowRadius: 24, shadowOffset: { width: 0, height: 10 }, elevation: 6 },
} as const;

/** Every colour this file defines, for the no-green check and the admin preview. */
export function allSkyColors(): string[] {
  const out: string[] = [];
  for (const m of ['glow', 'hush'] as const) for (const mode of ['light', 'dark', 'glass'] as const) {
    const c = skyColors(m, mode); out.push(c.bg, c.surface, c.surface2, c.ink, c.inkSoft, c.line, c.accent, c.accent2, c.onAccent, ...c.gradient, c.danger, ...c.warm);
    const g = skyGlass(m); out.push(...g.glows.map(x => x[0]), g.accent);
  }
  return out.filter(x => x.startsWith('#'));
}

/** R190 full rebuild: the preview's text scale for every screen that writes with T.* (sizes, line heights and weights; colours stay as set).
 *  Line heights keep Indian scripts unclipped. Called once at start-up, only while Skyline is ON. */
export function skylineType(T: Record<string, any>, type: Record<string, { fontSize: number; lineHeight: number; fontWeight: string }>) {
  const map: Record<string, string> = { h1: 'display', h2: 'title', h3: 'h3', body: 'body', small: 'label', tiny: 'tiny' };
  for (const k of Object.keys(map)) if (T[k] && type[map[k]]) Object.assign(T[k], type[map[k]], k === 'small' ? { fontWeight: '500' } : null, { letterSpacing: 0 });
}

/** R190 (owner: icons, not text symbols): a label that starts with a tick, cross or star, or ends with an arrow, gives its words
 *  and the icon to draw instead. Used by the kit only while Skyline is on. A star after a number ("4.5\u2605") is a rating and stays. */
export function skyWords(s: string): { text: string; icon?: 'check' | 'close' | 'star' } {
  if (typeof s !== 'string') return { text: s };
  let text = s.replace(/\s*[\u203A\u00BB\u2192]\s*$/u, ''); let icon: 'check' | 'close' | 'star' | undefined;
  const m = text.match(/^\s*([\u2713\u2714\u2717\u2715\u2605\u2606])\s*/u);
  if (m) { icon = '\u2713\u2714'.includes(m[1]) ? 'check' : '\u2717\u2715'.includes(m[1]) ? 'close' : 'star'; text = text.slice(m[0].length); }
  return text ? { text, icon } : { text: s };
}
