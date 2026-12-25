/** What the group call screen offers while it says "Joining…", and plain words for a microphone or camera that did not open. */
export const JOIN_SLOW = 12_000;
export type JoinHelp = 'failed' | 'slow' | null;
/** Never while the host is asked to let somebody in: that wait is a person's, not the line's. */
export const joinHelp = (x: { phase: string; lobby: boolean; failed: boolean; slow: boolean }): JoinHelp =>
  x.phase !== 'joining' || x.lobby ? null : x.failed ? 'failed' : x.slow ? 'slow' : null;
/** The line came back: ask by itself, but only what the person already asked for and was not answered. */
export const askAgain = (x: { phase: string; lobby: boolean; waitsForLine: boolean; asked: boolean }) =>
  x.phase === 'ended' || x.phase === 'in' ? false : x.waitsForLine || (x.phase === 'joining' && x.asked && !x.lobby);
export type MediaWhy = 'not_allowed' | 'none' | 'in_use' | null;
export const mediaWhy = (e: any): MediaWhy => {
  const n = String(e?.name ?? ''), m = String(e?.message ?? '');
  if (/NotAllowed|PermissionDenied|SecurityError/i.test(n) || /permission|not allowed/i.test(m)) return 'not_allowed';
  if (/NotFound|DevicesNotFound|Overconstrained/i.test(n)) return 'none';
  if (/NotReadable|TrackStart|AbortError/i.test(n)) return 'in_use';
  return null;
};
/** A call that waited for the line begins by itself only while the person still expects it. */
export const lineLate = (since: number, now: number) => now - since > 120_000;
