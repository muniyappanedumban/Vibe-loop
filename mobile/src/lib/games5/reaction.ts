// Reaction Race (R51): wait for the change, tap fast; a tap before the change is a miss. Best average of 5.
export type RR = { round: number; times: (number | null)[]; waitingSince: number | null; goAt: number | null };
export const rrNew = (): RR => ({ round: 0, times: [], waitingSince: null, goAt: null });
export const rrStart = (s: RR, now: number, delayMs: number): RR => ({ ...s, waitingSince: now, goAt: now + Math.max(800, Math.min(4000, delayMs)) });
export function rrTap(s: RR, now: number): RR {
  if (s.goAt == null || s.round >= 5) return s;
  const t = now < s.goAt ? null : now - s.goAt;   // early = miss
  return { round: s.round + 1, times: [...s.times, t], waitingSince: null, goAt: null };
}
export const rrDone = (s: RR) => s.round >= 5;
export const rrAverage = (s: RR) => { const ok = s.times.filter((x): x is number => x != null); return ok.length ? Math.round(ok.reduce((a, b) => a + b, 0) / ok.length) : null; };
