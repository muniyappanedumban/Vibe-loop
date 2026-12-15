// Business Messaging API (owner 15 Dec): what the admin card checks before it saves. Prices are paise and set by the admin only; none is filled in.
export type BizApiSettings = { rule24h: boolean; verifiedOnly: boolean; priceModel: 'message' | 'monthly' | 'both'; msgPaise: number | null; monthPaise: number | null; perKeyDay: number; perMinute: number; keysPerOrg: number;
  purposes: Record<string, boolean>; plansOff: string[]; frozen: boolean; slowReports: number; slowPerMinute: number };
export const PURPOSE_WORDS: Record<string, string> = { otp: 'Sign-in codes', alerts: 'Alerts', inbox: 'Inbox replies', offers: 'Offers', signin: 'Sign in with LoopVib', payInChat: 'Pay in chat', raji: 'RAJI replies', places: 'Places and ads' };
export const MODELS = [['message', 'Per message'], ['monthly', 'Per month'], ['both', 'Both']] as const;

const whole = (s: string, lo: number, hi: number) => /^\d+$/.test(s.trim()) && Number(s) >= lo && Number(s) <= hi;
/** The first thing wrong with the numbers typed, or null. An empty price means "not set". */
export function settingsProblem(v: { perKeyDay: string; perMinute: string; keysPerOrg: string; msgPaise: string; monthPaise: string; slowReports?: string; slowPerMinute?: string }): string | null {
  if (!whole(v.perKeyDay, 1, 100000)) return 'Messages per key per day: a whole number from 1 to 100,000.';
  if (!whole(v.perMinute, 1, 10000)) return 'Messages per business per minute: a whole number from 1 to 10,000.';
  if (!whole(v.keysPerOrg, 1, 50)) return 'Keys per business: a whole number from 1 to 50.';
  if (v.slowReports !== undefined && !whole(v.slowReports, 0, 1000)) return 'Reports before slow-down: a whole number from 0 to 1,000.';
  if (v.slowPerMinute !== undefined && !whole(v.slowPerMinute, 1, 10000)) return 'Slowed messages per minute: a whole number from 1 to 10,000.';
  if (v.msgPaise.trim() && !whole(v.msgPaise, 0, 100000)) return 'Price per message: paise, a whole number up to 100,000, or empty.';
  if (v.monthPaise.trim() && !whole(v.monthPaise, 0, 100000000)) return 'Price per month: paise, a whole number, or empty.';
  return null;
}
export const price = (paise: number | null) => paise == null ? 'not set' : `₹${(paise / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
