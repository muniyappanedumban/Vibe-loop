// The smaller copy of a picture for the place it is shown in (server: media_sizes.py, features.mediaSizes). Only for showing: what is sent back or opened full screen keeps the plain link.
export const SIZES = [160, 720, 1280];
/** `side`: the shorter side on screen, `ratio`: pixels per point. Anything that isn't a stored picture of ours stays as it is. */
export function sizedUrl(uri: string, api: string, side: number, ratio: number): string {
  const path = api && uri.startsWith(api) ? uri.slice(api.length) : null;
  if (!path || !/^\/media\/[A-Za-z0-9]+\.(jpe?g|png|webp)(\?|$)/.test(path) || /[?&]w=/.test(path)) return uri;
  const w = SIZES.find(x => x >= side * ratio * 0.9);      // a tenth less isn't seen
  return w ? `${uri}${path.includes('?') ? '&' : '?'}w=${w}` : uri;
}
