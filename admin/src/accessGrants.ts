// R136 item 1-2 / R132 screen 57 (vibeloop2 access.py, wallet.py): who may use what, and wallet credits. Pure; test/accessGrants.test.ts. The server checks again.
export type Grant = { id: string; subject: string; subjectId: string; feature: string; mode: string; model: string; parts: string[] | null; startAt: number; endAt: number | null; priceCode: string | null; reason: string; revokedAt: number | null; uses?: number | null };
export type Form = { subject: string; subjectId: string; feature: string; mode: string; model: string; parts: string; priceCode: string; reason: string; uses: string };
export const SUBJECTS: [string, string][] = [['user', 'One person'], ['creator', 'A creator'], ['employee', 'A staff member'], ['advertiser', 'An advertiser'], ['zone', 'A state or zone (IN-TN)'], ['group', 'A group']];
export const MODELS: [string, string][] = [['free', 'Free'], ['paid', 'Paid'], ['partial', 'Only some parts'], ['denied', 'Not allowed']];
export const EMPTY: Form = { subject: 'user', subjectId: '', feature: '', mode: 'both', model: 'free', parts: '', priceCode: '', reason: '', uses: '' };
/** What a number of times can be set for: each is counted when a film is asked for (access_uses.py). */
export const COUNTED = ['hd_export', 'uhd_export', 'watermark_free'];
export const hasUses = (f: Form) => f.model === 'free' && COUNTED.includes(f.feature.trim());
export const timesWords = (n?: number | null) => (n ? `${n} ${n === 1 ? 'time' : 'times'} each` : '');
/** Why the server decided (access.py), in plain words. */
export const WHY: Record<string, string> = { legal: 'blocked by law or safety (no admin setting changes this)', switch_off: 'the feature is switched off', granted: 'an admin gave access', denied: 'an admin refused access',
  plan: 'their plan or a purchase includes it', not_entitled: 'their plan does not include it', pref_off: 'they turned it off themselves' };

export function grantBody(f: Form, endAt: number | null, now: number, startAt: number | null = null): { body?: object; problem?: string } {
  const parts = f.parts.split(',').map(x => x.trim()).filter(Boolean);
  if (!f.subjectId.trim()) return { problem: 'Say who it is for' };
  if (f.feature.trim().length < 2) return { problem: 'Choose a feature' };
  if (f.model === 'partial' && !parts.length) return { problem: 'Name the parts they may use' };
  if (f.model === 'paid' && !f.priceCode.trim()) return { problem: 'A paid grant needs its price-book code' };
  if (endAt !== null && endAt <= now) return { problem: 'The end must be in the future' };
  if (endAt !== null && startAt !== null && startAt >= endAt) return { problem: 'The end must be after the start' };
  const uses = hasUses(f) ? f.uses.trim() : '';
  if (uses && !(/^\d+$/.test(uses) && Number(uses) >= 1 && Number(uses) <= 1000)) return { problem: 'How many times: 1 to 1000, or empty for no limit' };
  if (f.reason.trim().length < 5) return { problem: 'Write why (5 characters or more)' };
  return { body: { subject: f.subject, subjectId: f.subjectId.trim(), feature: f.feature.trim(), mode: f.mode, model: f.model, reason: f.reason.trim(), endAt, ...(startAt ? { startAt } : {}),
    ...(uses ? { uses: Number(uses) } : {}), ...(f.model === 'partial' ? { parts } : {}), ...(f.model === 'paid' ? { priceCode: f.priceCode.trim() } : {}) } };
}
export const stateOf = (g: Grant, now: number) => (g.revokedAt ? 'ended' : g.endAt && g.endAt <= now ? 'expired' : g.startAt > now ? 'not started' : 'active');

export type Credit = { uid: string; kind: 'credit' | 'debit'; amount: string; reason: string };
export function creditProblem(c: Credit): string | null {
  if (!c.uid.trim()) return 'Say whose credits';
  if (!/^[1-9]\d*$/.test(c.amount.trim())) return 'A whole number of credits';
  return c.reason.trim().length < 5 ? 'Write why (5 characters or more)' : null;
}
