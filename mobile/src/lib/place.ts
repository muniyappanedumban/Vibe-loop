// Place labels never show coordinates (owner, 29 Nov): "Near 12.91, 77.56" on a public post reveals where someone is.
export const COORD = /-?\d{1,3}\.\d+\s*,\s*-?\d{1,3}\.\d+/;
export const isCoordLabel = (s?: string | null) => !!s && COORD.test(s);
/** The city from the signed-in profile, else "Nearby". */
export function fallbackPlace(): string {
  try {
    const { useChat } = require('../chat/useChat'); const city = String((useChat.getState().profile as any)?.city || '').trim();
    if (city && !isCoordLabel(city)) return city.slice(0, 80);
  } catch { /* no profile yet */ }
  return 'Nearby';
}
/** Keep real place names; replace a coordinate label. */
export const safePlace = (s?: string | null) => (s && !isCoordLabel(s) ? s : fallbackPlace());
/** For showing stored posts: hide an old coordinate label. */
export const shownPlace = (s?: string | null) => (isCoordLabel(s) ? null : s ?? null);
