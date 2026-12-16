// Continue watching and playlists (owner 16 Dec, M6 and M7): small rules, tested in test/playlist.test.ts.
/** How much of the video is behind me, 0 to 1. Null when its length is not known. */
export const partOf = (at: number, dur: number | null): number | null => (dur && dur > 0 ? Math.min(1, Math.max(0, at / dur)) : null);
/** Whole minutes still to go, at least 1. Null when its length is not known. */
export const leftOf = (at: number, dur: number | null): number | null => (dur && dur > at ? Math.max(1, Math.round((dur - at) / 60)) : null);
/** The list with one entry moved a place up (-1) or down (1). At the edge, or unknown: the same list. */
export function moved(ids: readonly string[], id: string, by: 1 | -1): string[] {
  const i = ids.indexOf(id), j = i + by; const out = [...ids]; if (i < 0 || j < 0 || j >= out.length) return out;
  [out[i], out[j]] = [out[j], out[i]]; return out;
}
