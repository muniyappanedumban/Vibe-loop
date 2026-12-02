// R144 (owner 29 Nov, via R141 audit): location at sign-in and at account switch, ONLY with the person's say-so.
// Our own explanation comes before the phone's prompt (Play/App Store rule). "Not now" is respected for 30 days. Never in Hush. Strict OFF.
export type Choice = 'none' | 'approx' | 'precise';
export type ConsentState = { choice: Choice | null; noticeVersion?: string; decidedAt?: number | null };
export const NOTICE_VERSION = '2026-12-03';
export const NOT_NOW_DAYS = 30;
export const LOCATION_NOTICE = 'VibeLoop can use where you are to show nearby places and local offers. Approximate means your area (about 1 km). Precise means your exact spot. You can change this or turn it off any time in Settings. We never use it in Hush.';

/** Ask only when the feature is on, the person has never decided, and they didn't say "Not now" in the last 30 days. */
export function shouldAsk(on: boolean, s: ConsentState | null, notNowAt: number | null, now = Date.now()): boolean {
  if (!on || !s) return false;
  if (s.choice !== null) return false;
  return !(notNowAt && now - notNowAt < NOT_NOW_DAYS * 86_400_000);
}
/** What may be sent: nothing without a yes; about 1 km unless the person chose precise AND the phone granted precise. */
export function pointFor(choice: Choice | null, lat: number, lng: number, accuracyM: number, phonePrecise: boolean): { lat: number; lng: number; accuracyM: number } | null {
  if (choice !== 'approx' && choice !== 'precise') return null;
  if (!Number.isFinite(lat) || !Number.isFinite(lng) || Math.abs(lat) > 90 || Math.abs(lng) > 180) return null;
  if (choice === 'precise' && phonePrecise) return { lat: +lat.toFixed(5), lng: +lng.toFixed(5), accuracyM: Math.round(accuracyM) };
  return { lat: +lat.toFixed(2), lng: +lng.toFixed(2), accuracyM: Math.max(1000, Math.round(accuracyM)) };
}
export const notNowKey = (account: string) => `vl-loc-notnow-${account}`;
