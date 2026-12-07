// R138 (owner confirmed, R139): the Ads Manager shows the Advertiser ID, the same 5-character short ID the app shows
// (same pool for advertiser/business accounts, server v2). Strict OFF: only when /app-config features.short_id === true.
export const SHORT_ID_FLAG = 'short_id';
const ALPHABET = /^[ABCDEFGHJKMNPQRSTUVWXYZ23456789]{5}$/;
/** The ID to show, or null: switch on, a well-formed ID (5 chars from the safe alphabet, at least one letter and one digit). */
export function advertiserId(features: Record<string, unknown> | undefined | null, shortId: unknown): string | null {
  if (features?.[SHORT_ID_FLAG] !== true || typeof shortId !== 'string') return null;
  const s = shortId.trim().toUpperCase();
  return ALPHABET.test(s) && /[A-Z]/.test(s) && /\d/.test(s) ? s : null;
}
