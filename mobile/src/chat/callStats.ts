// Call smoothness numbers (features.callStats, OFF): how long a call took to connect after it was answered, and how many video frames were
// dropped. Counted on the phone, sent once when the call ends, kept by the server only as daily totals (no person, no call id). Pure, for node tests.
export type CallStat = { t0: number; joinMs: number | null; dec: number; drop: number; rtt: number | null; sent: boolean };
export const newStat = (): CallStat => ({ t0: 0, joinMs: null, dec: 0, drop: 0, rtt: null, sent: false });
/** The answer was given (or arrived) at t0; the first "connected" after it is the join time. A reconnect later does not count again. */
export function noteJoin(s: CallStat, now: number): void { if (s.t0 && s.joinMs === null) s.joinMs = Math.max(0, Math.min(120_000, now - s.t0)); }
/** One getStats row: the newest totals of the video we receive, and the round trip of the pair in use. */
export function noteRow(s: CallStat, r: any): void {
  if (r?.type === 'inbound-rtp' && (r.kind === 'video' || r.mediaType === 'video')) { if (typeof r.framesDecoded === 'number') s.dec = r.framesDecoded; if (typeof r.framesDropped === 'number') s.drop = r.framesDropped; }
  if (r?.type === 'candidate-pair' && (r.nominated || r.state === 'succeeded') && typeof r.currentRoundTripTime === 'number') s.rtt = r.currentRoundTripTime;
}
/** What is sent, or null when there is nothing true to say (never connected, or already sent). */
export function statBody(s: CallStat, media: 'audio' | 'video', os: string): { joinMs: number; framesDecoded: number; framesDropped: number; rttMs: number | null; media: string; platform: string } | null {
  if (s.sent || s.joinMs === null) return null;
  return { joinMs: s.joinMs, framesDecoded: Math.max(0, Math.round(s.dec)), framesDropped: Math.max(0, Math.round(s.drop)), rttMs: s.rtt === null ? null : Math.round(s.rtt * 1000), media, platform: os === 'ios' || os === 'android' ? os : 'web' };
}
