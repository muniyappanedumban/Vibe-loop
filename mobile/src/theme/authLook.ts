// R106: Stage and Aura dress the first screens too (splash, onboarding, sign-in / sign-up). Only while that design is on
// (theme/designs `design()`); with no design on, these are exactly today's colours. Colours come from backend/app/designs.py LOOKS.
import type { DesignName } from './designs';
export type AuthLook = { night: [string, string]; hero: string[]; heroRadius: number; blobs: [string, string] | null; align: 'left' | 'center'; moji: boolean; kicker: boolean };
const TODAY: AuthLook = { night: ['#24242E', '#0E1838'], hero: ['#1B2F86', '#0B1F24'], heroRadius: 30, blobs: null, align: 'left', moji: true, kicker: false };
const LOOKS: Record<DesignName, AuthLook> = {
  // Stage: a dark stage with one strong spotlight colour; squarer cards.
  stage: { night: ['#06070D', '#14172A'], hero: ['#2746E8', '#1B2A7A', '#06070D'], heroRadius: 22, blobs: ['#2746E8', '#E5488A'], align: 'left', moji: false, kicker: true },   // a bold VIBELOOP kicker in place of the emoji row
  // Tiles: bold electric-blue tiles with a lime spark; square-ish cards.
  tiles: { night: ['#0A0B10', '#181A24'], hero: ['#2442EC', '#12152A'], heroRadius: 26, blobs: ['#2442EC', '#CFF65B'], align: 'left', moji: false, kicker: true },
  // Saffron: warm saffron to deep teal, square corners.
  saffron: { night: ['#140D07', '#22170E'], hero: ['#C2410C', '#9A3412', '#0F766E'], heroRadius: 8, blobs: ['#C2410C', '#0F766E'], align: 'left', moji: true, kicker: true },
  // Clean light: calm deep blue on white, no blobs.
  clean: { night: ['#0E1116', '#171B22'], hero: ['#1D4ED8', '#1E3A8A'], heroRadius: 18, blobs: null, align: 'left', moji: false, kicker: true },
  // Midnight: deep navy with a cyan edge.
  midnight: { night: ['#05070F', '#0E1324'], hero: ['#0E1324', '#3B4FD8', '#0E7490'], heroRadius: 28, blobs: ['#3B4FD8', '#0E7490'], align: 'center', moji: true, kicker: false },
  // Aura: a soft glow from indigo to rose; rounder cards.
  aura: { night: ['#0B0A1C', '#1D1B36'], hero: ['#4A3FD0', '#7B3FC4', '#C2408F'], heroRadius: 36, blobs: ['#7B3FC4', '#C2408F'], align: 'center', moji: true, kicker: false },   // centred, the emoji row floats
};
/** The look for the first screens. Pure, tested. */
export const authLook = (d: DesignName | null | undefined): AuthLook => (d && LOOKS[d]) || TODAY;
