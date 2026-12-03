/** Audit A/W9: how the person's Glow home starts. "auto" is the app's own design. Nothing changes unless features.homeLayout === true. Pure (test/homeLayout.test.ts). */
export const LAYOUTS = ['auto', 'feed', 'grid', 'loops'] as const;
export type HomeLayout = (typeof LAYOUTS)[number];
export const cleanLayout = (v: any): HomeLayout => (LAYOUTS.includes(v) ? v : 'auto');
/** grid: Drops as tiles. loops: the person's Loops come before the Drops. designGrid: what the admin's design does by itself. */
export function homeLook(features: any, mine: HomeLayout, designGrid: boolean): { grid: boolean; loops: boolean } {
  const m = features?.homeLayout === true ? mine : 'auto';
  return { grid: m === 'grid' || (m !== 'feed' && designGrid), loops: m === 'loops' };
}
/** The Loops worth opening first: those still in a test, then released ones. Never archived ones or drafts. */
export const firstLoops = <L extends { status: string }>(all: L[]): L[] => ['testing', 'released'].flatMap(s => all.filter(l => l.status === s)).slice(0, 10);
