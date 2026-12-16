// Our own apps' tiles (NXA Ride): which small drawing belongs to what just happened. Another app's tile has none of its own,
// only the two that fit every app (not installed, the store opens).
export type TileStep = 'rest' | 'pressed' | 'opened' | 'missing' | 'store' | 'back';
const OWN: Record<string, Partial<Record<TileStep, string>>> = {
  nxaride: { rest: 'both.moment_onetap_12', pressed: 'both.moment_onetap_15', opened: 'both.moment_onetap_15', back: 'both.moment_onetap_19' },
};
export const tileMoment = (id: string, step: TileStep): string | null =>
  step === 'missing' ? 'both.moment_onetap_16' : step === 'store' ? 'both.moment_onetap_17' : OWN[id]?.[step] ?? null;
