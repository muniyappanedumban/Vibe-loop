// R4 wellbeing usage reporting: the rule, pure (test/r4Wellbeing.test.ts). Strict switch: a missing key (before app-config loads,
// an older server, the offline default) means OFF, so nothing is reported without the admin's yes (vibeloop7 read of 2b4eaf2cf).
export type UsageStep = { send: number; keep: number };
/** pending = minutes counted so far. Send whole minutes (≤60) only when signed in and wellbeing === true; when skipped because the
 *  switch is off or nobody is signed in, the minutes are dropped, so turning it on later never sends old time. */
export function usageStep(pending: number, signedIn: boolean, features: Record<string, unknown> | null | undefined): UsageStep {
  if (!signedIn || features?.wellbeing !== true) return { send: 0, keep: 0 };
  const minutes = Math.min(60, Math.floor(pending));
  return minutes < 1 ? { send: 0, keep: pending } : { send: minutes, keep: pending - minutes };
}
