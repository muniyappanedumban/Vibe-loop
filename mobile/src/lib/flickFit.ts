// Flicks viewer that follows the video's shape (features.flickFit, OFF): a portrait clip fills the screen, a landscape or
// square one is shown whole (no cropped faces); the viewer can switch fit/fill, and pinch to zoom (back to 1x on release,
// so the vertical swipe between Flicks keeps working). OFF = today's look (always fill).
export type FlickFit = 'contain' | 'cover';
/** The fit shown: the person's own choice for this clip, else whole for wide/square clips and fill for portrait ones. */
export function flickFit(on: boolean, size: { width: number; height: number } | null, choice: FlickFit | null): FlickFit {
  if (!on) return 'cover';
  if (choice) return choice;
  return size && size.width > 0 && size.height > 0 && size.height > size.width * 1.05 ? 'cover' : size ? 'contain' : 'cover';
}
export const ZOOM_MAX = 4;
/** Pinch scale from the starting finger distance and the current one, held between 1x and ZOOM_MAX. */
export const pinchScale = (d0: number, d: number) => !(d0 > 0) || !(d > 0) ? 1 : Math.min(ZOOM_MAX, Math.max(1, d / d0));
