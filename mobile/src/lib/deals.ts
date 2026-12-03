// Words and next steps of paid partnerships (test/deals.test.ts).
export type DealStatus = 'applied' | 'accepted' | 'rejected' | 'withdrawn' | 'delivered' | 'fix' | 'verified' | 'paid';
export type Step = 'withdraw' | 'deliver' | 'accept' | 'reject' | 'verify' | 'request_fix' | 'pay';
const STEPS: Record<DealStatus, { creator: Step[]; business: Step[] }> = { applied: { creator: ['withdraw'], business: ['accept', 'reject'] }, accepted: { creator: ['deliver', 'withdraw'], business: ['reject'] },
  delivered: { creator: [], business: ['verify', 'request_fix'] }, fix: { creator: ['deliver'], business: [] }, verified: { creator: [], business: ['pay'] },
  rejected: { creator: [], business: [] }, withdrawn: { creator: [], business: [] }, paid: { creator: [], business: [] } };
/** What each side can do now. */
export const dealSteps = (s: DealStatus, side: 'creator' | 'business'): Step[] => STEPS[s]?.[side] ?? [];
const SAYS: Record<DealStatus, { creator: string; business: string }> = {
  applied: { creator: 'The business hasn’t answered yet', business: 'Wants to work with you' }, accepted: { creator: 'You’re in: post it with #ad and hand it in', business: 'Working on it' },
  delivered: { creator: 'The business is checking your work', business: 'Handed in: check the post' }, fix: { creator: 'The business asks for a change', business: 'Asked for a change' },
  verified: { creator: 'Work accepted. Not paid yet', business: 'Work accepted. Not paid yet' }, paid: { creator: 'Paid', business: 'Paid' },
  rejected: { creator: 'Not selected', business: 'Not selected' }, withdrawn: { creator: 'You pulled out', business: 'Pulled out' } };
export const dealSays = (s: DealStatus, side: 'creator' | 'business'): string => SAYS[s]?.[side] ?? s;
/** The post must say that it is paid (as the server asks). */
export const saysItIsPaid = (p: { text?: string | null; tags?: string[] | null }): boolean => [...(p.tags ?? []).map(t => `#${t.replace(/^#/, '')}`), ...(p.text ?? '').split(/\s+/)].some(w => /^#(ad|paidpartnership)[.,!]*$/i.test(w));
