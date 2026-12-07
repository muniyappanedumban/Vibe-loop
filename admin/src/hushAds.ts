// R149 (owner, 3 Dec): ads in Hush, one switch per place. The ads policy's list of allowed places is the one source (server: ads_auction.HUSH_PLACEMENTS). Pure; test/hushAds.test.ts.
export const HUSH_PLACES: [string, string][] = [['hush_inbox', 'Chat list'], ['hush_moods', 'Moods'], ['hush_channels', 'Channels'], ['hush_directory', 'Directory']];

/** The list to save: only this one place changes. null when nothing would be left (the server refuses an empty list). */
export function withPlace(now: string[], place: string, on: boolean): string[] | null {
  const next = on ? [...new Set([...now, place])] : now.filter(p => p !== place);
  return next.length ? next : null;
}
