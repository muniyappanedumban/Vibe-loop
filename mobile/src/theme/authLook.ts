// R106: Stage and Aura dress the first screens too (splash, onboarding, sign-in / sign-up). Only while that design is on
// (theme/designs `design()`); with no design on, these are exactly today's colours. Colours come from backend/app/designs.py LOOKS.
import type { ViewStyle } from 'react-native';
import type { DesignName, SixName } from './designs';
import { ELEVEN, isEleven } from './eleven';
import { cardLook } from './designLook';
export type AuthLook = { night: [string, string]; hero: string[]; heroRadius: number; blobs: [string, string] | null; align: 'left' | 'center'; moji: boolean; kicker: boolean; accent: string | null };   // accent: the bright word on the (always dark) welcome slides; null = the theme's own
const TODAY: AuthLook = { night: ['#24242E', '#0E1838'], hero: ['#1B2F86', '#0B1F24'], heroRadius: 30, blobs: null, align: 'left', moji: true, kicker: false, accent: null };
const LOOKS: Record<SixName, AuthLook> = {
  // Stage: a dark stage with one strong spotlight colour; squarer cards.
  stage: { night: ['#06070D', '#14172A'], hero: ['#2746E8', '#1B2A7A', '#06070D'], heroRadius: 22, blobs: ['#2746E8', '#E5488A'], align: 'left', moji: false, kicker: true, accent: null },   // a bold VIBELOOP kicker in place of the emoji row
  // Tiles: bold electric-blue tiles with a lime spark; square-ish cards.
  tiles: { night: ['#0A0B10', '#181A24'], hero: ['#2442EC', '#12152A'], heroRadius: 26, blobs: ['#2442EC', '#CFF65B'], align: 'left', moji: false, kicker: true, accent: '#CFF65B' },
  // Saffron: warm saffron to deep teal, square corners.
  saffron: { night: ['#140D07', '#22170E'], hero: ['#C2410C', '#9A3412', '#0F766E'], heroRadius: 8, blobs: ['#C2410C', '#0F766E'], align: 'left', moji: true, kicker: true, accent: '#FB923C' },
  // Clean light: calm deep blue on white, no blobs.
  clean: { night: ['#0E1116', '#171B22'], hero: ['#1D4ED8', '#1E3A8A'], heroRadius: 18, blobs: null, align: 'left', moji: false, kicker: true, accent: '#60A5FA' },
  // Midnight: deep navy with a cyan edge.
  midnight: { night: ['#05070F', '#0E1324'], hero: ['#0E1324', '#3B4FD8', '#0E7490'], heroRadius: 28, blobs: ['#3B4FD8', '#0E7490'], align: 'center', moji: true, kicker: false, accent: '#67E8F9' },
  // Aura: a soft glow from indigo to rose; rounder cards.
  aura: { night: ['#0B0A1C', '#1D1B36'], hero: ['#4A3FD0', '#7B3FC4', '#C2408F'], heroRadius: 36, blobs: ['#7B3FC4', '#C2408F'], align: 'center', moji: true, kicker: false, accent: '#F472B6' },   // centred, the emoji row floats
};
/** The look for the first screens. Pure, tested. */
export const authLook = (d: DesignName | null | undefined): AuthLook => isEleven(d) ? ELEVEN[d].auth : (d && LOOKS[d]) || TODAY;

/** R106b: how each design lays the first screens out (the colours are authLook's). null/false everywhere = today's layout exactly.
 *  panel: the form's own surface; lift: how far it slides up over the top card; seg: tab shape; copyFirst: welcome slides say it before they show it. */
export type AuthLayout = { panel: 'card' | 'edge' | null; lift: number; seg: ViewStyle | null; copyFirst: boolean; center: boolean; points: ViewStyle | null };
const PLAIN: AuthLayout = { panel: null, lift: 0, seg: null, copyFirst: false, center: false, points: null };
const LAYOUTS: Record<SixName, AuthLayout> = {
  stage: { panel: 'card', lift: 26, seg: { height: 50, borderRadius: 25 }, copyFirst: false, center: false, points: null },                                                        // the form floats over the stage
  tiles: { panel: null, lift: 0, seg: { height: 64, borderRadius: 20 }, copyFirst: true, center: false, points: { backgroundColor: 'rgba(255,255,255,0.09)', borderRadius: 20, padding: 14 } },   // big tile buttons
  aura: { panel: 'card', lift: 0, seg: { height: 48, borderRadius: 24 }, copyFirst: false, center: true, points: { backgroundColor: 'rgba(255,255,255,0.10)', borderRadius: 26, padding: 12 } },    // a glass sheet, centred words
  saffron: { panel: 'edge', lift: 0, seg: { height: 48, borderRadius: 8 }, copyFirst: true, center: false, points: null },                                                         // a saffron edge down the form
  clean: { panel: 'card', lift: 0, seg: { height: 46, borderRadius: 12 }, copyFirst: true, center: false, points: null },
  midnight: { panel: 'card', lift: 18, seg: { height: 48, borderRadius: 16 }, copyFirst: false, center: true, points: { borderWidth: 1, borderColor: 'rgba(103,232,249,0.35)', borderRadius: 18, padding: 12 } },
};
export const authLayout = (d: DesignName | null | undefined): AuthLayout => isEleven(d) ? ELEVEN[d].form : (d && LAYOUTS[d]) || PLAIN;
/** The form's surface, from the design's own card shape. undefined = no surface (today). */
export function authPanel(d: DesignName | null | undefined, dark: boolean, surface: string): ViewStyle | undefined {
  const l = authLayout(d); if (!l.panel) return undefined;
  if (l.panel === 'edge') return { borderLeftWidth: 4, borderLeftColor: dark ? '#FB923C' : '#C2410C', paddingLeft: 14, marginTop: 14 };
  return { backgroundColor: surface, paddingHorizontal: 14, paddingBottom: 16, marginTop: l.lift ? -l.lift : 14, ...cardLook(d, dark) };
}
