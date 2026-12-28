// The colour cover behind a story or post made without a picture (owner phone fault 29 Dec, lane 6): no hard purple
// gradient anywhere. The cover is a soft wash of the person's chosen hue that follows the theme: a pale tint in light,
// a deep tone in dark, a translucent frosted tint in glass (vibeloop7's modes). Pure, so it is tested.
export type CoverMode = 'light' | 'dark' | 'glass';
export type CoverLook = { /** two-stop wash, nearly one colour */ colors: [string, string]; /** words on the cover */ ink: string; /** quieter words */ soft: string; /** hairline edge (glass only) */ line: string | null };

const turn = (h: number) => ((Math.round(h) % 360) + 360) % 360;

export function coverLook(hue: number, mode: CoverMode): CoverLook {
  const h = turn(hue);
  if (mode === 'light') return { colors: [`hsl(${h},45%,93%)`, `hsl(${turn(h + 12)},40%,88%)`], ink: '#0E1838', soft: '#545B72', line: null };
  if (mode === 'dark') return { colors: [`hsl(${h},28%,17%)`, `hsl(${turn(h + 12)},26%,12%)`], ink: '#FFFFFF', soft: 'rgba(255,255,255,0.72)', line: null };
  return { colors: [`hsla(${h},40%,62%,0.30)`, `hsla(${turn(h + 12)},36%,52%,0.22)`], ink: '#FFFFFF', soft: 'rgba(255,255,255,0.78)', line: 'rgba(255,255,255,0.22)' };
}

/** The colour cover on the Create page is a small preview tile, not a full-height block. */
export const COVER_TILE = { h: 112, w: 168, radius: 18, text: 15 } as const;
