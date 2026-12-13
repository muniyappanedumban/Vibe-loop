// R144 (owner 29 Nov, via R141 audit): location at sign-in and at account switch, ONLY with the person's say-so.
// Our own explanation comes before the phone's prompt (Play/App Store rule). "Not now" is respected for 30 days. Never in Hush. Strict OFF.
export type Choice = 'none' | 'approx' | 'precise';
export type ConsentState = { choice: Choice | null; noticeVersion?: string; decidedAt?: number | null };
export const NOTICE_VERSION = '2026-12-03';
export const NOT_NOW_DAYS = 30;
/** What it is for comes first (vibeloop5): ads. "Precise" is named only where LoopVib has opened it (features.location_precise). */
export const locationNotice = (precise: boolean) => `LoopVib would use where you are to show you ads and offers near you. Approximate means your area, about 1 km.${precise ? ' Precise means your exact spot.' : ''} We keep only the latest one. You can change this or turn it off any time in Settings, under Privacy & data. We never use it in Hush.`;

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

/** Reads and sends one point for ONE account. The account is checked again after every wait: a switch meanwhile means nothing is sent (the call would carry the new account's sign-in). */
export async function sendPoint(d: { choice: Choice | null; mine(): boolean; permission(): Promise<{ granted: boolean; precise: boolean }>; position(high: boolean): Promise<{ lat: number; lng: number; accuracyM: number }>; post(p: { lat: number; lng: number; accuracyM: number }): Promise<any> }): Promise<boolean> {
  if ((d.choice !== 'approx' && d.choice !== 'precise') || !d.mine()) return false;
  const perm = await d.permission(); if (!perm.granted || !d.mine()) return false;
  const at = await d.position(d.choice === 'precise' && perm.precise); if (!d.mine()) return false;
  const p = pointFor(d.choice, at.lat, at.lng, at.accuracyM, perm.precise); if (!p) return false;
  await d.post(p); return true;
}

/** The place question waits for the papers (APK215 fault 7): a required one still open means not now; papers not loaded yet
 *  means wait, unless the wait is over (an old server never answers). */
export const mayAskPlace = (c: { needsConsent?: string[] } | null | undefined, required: (d: string) => boolean, waited = false): boolean =>
  c ? !(c.needsConsent ?? []).some(required) : waited;
