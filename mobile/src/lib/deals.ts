// Words and next steps of paid partnerships (test/deals.test.ts).
export type DealStatus = 'invited' | 'applied' | 'accepted' | 'rejected' | 'withdrawn' | 'delivered' | 'fix' | 'verified' | 'paid';
export type Step = 'withdraw' | 'deliver' | 'accept' | 'reject' | 'verify' | 'request_fix' | 'pay';
const STEPS: Record<DealStatus, { creator: Step[]; business: Step[] }> = { invited: { creator: [], business: [] }, applied: { creator: ['withdraw'], business: ['accept', 'reject'] }, accepted: { creator: ['deliver', 'withdraw'], business: ['reject'] },
  delivered: { creator: [], business: ['verify', 'request_fix'] }, fix: { creator: ['deliver'], business: [] }, verified: { creator: [], business: ['pay'] },
  rejected: { creator: [], business: [] }, withdrawn: { creator: [], business: [] }, paid: { creator: [], business: [] } };
/** What each side can do now. */
export const dealSteps = (s: DealStatus, side: 'creator' | 'business'): Step[] => STEPS[s]?.[side] ?? [];
const SAYS: Record<DealStatus, { creator: string; business: string }> = {
  invited: { creator: 'A business invites you', business: 'Invited, no answer yet' },
  applied: { creator: 'The business hasn’t answered yet', business: 'Wants to work with you' }, accepted: { creator: 'You’re in: post it with #ad and hand it in', business: 'Working on it' },
  delivered: { creator: 'The business is checking your work', business: 'Handed in: check the post' }, fix: { creator: 'The business asks for a change', business: 'Asked for a change' },
  verified: { creator: 'Work accepted. Not paid yet', business: 'Work accepted. Not paid yet' }, paid: { creator: 'Paid', business: 'Paid' },
  rejected: { creator: 'Not selected', business: 'Not selected' }, withdrawn: { creator: 'You pulled out', business: 'Pulled out' } };
export const dealSays = (s: DealStatus, side: 'creator' | 'business'): string => SAYS[s]?.[side] ?? s;
/** The post must say that it is paid (as the server asks). */
export const saysItIsPaid = (p: { text?: string | null; tags?: string[] | null }): boolean => [...(p.tags ?? []).map(t => `#${t.replace(/^#/, '')}`), ...(p.text ?? '').split(/\s+/)].some(w => /^#(ad|paidpartnership)[.,!]*$/i.test(w));

// ---- creator campaigns (features.brandCampaigns; .coord/CAMPAIGN_API.md): the server says in `can` what this person may press now.
export type Offer = { n: number; by: 'brand' | 'creator'; amount: number; what: string; until: number; at: number };
export type Agreement = { n: number; amount: number; what: string; until: number; text: string; brandAt: number; creatorAt: number };
/** The steps to draw. A server that sends no `can` (the switch is off) gets today's steps. */
export const stepsNow = (x: { status: DealStatus; can?: string[] }, side: 'creator' | 'business'): Step[] =>
  x.can ? (['deliver', 'withdraw', 'accept', 'verify', 'request_fix', 'pay', 'reject'] as Step[]).filter(s => x.can!.includes(s)) : dealSteps(x.status, side);
export type OfferSlip = 'amount' | 'what' | 'day';
/** What is wrong with a typed offer, or null. The lowest and highest fee are the admin's, so the server says those. */
export const offerSlip = (amount: number | null, what: string, until: number, now: number): OfferSlip | null =>
  !amount || amount < 0 ? 'amount' : what.trim().length < 5 ? 'what' : !(until > now) ? 'day' : null;
/** Pages of a list put together: nothing stands twice when something new came in between. */
export const joinPage = <T extends { id: string }>(have: T[], more: T[]): T[] => { const seen = new Set(have.map(x => x.id)); return [...have, ...more.filter(x => !seen.has(x.id))]; };
/** The question after "?" for the search, without empty parts. */
export const findQuery = (f: Record<string, string | null | undefined>): string => { const q = Object.entries(f).filter(([, v]) => v && v.trim()).map(([k, v]) => `${k}=${encodeURIComponent(v!.trim())}`).join('&'); return q ? `?${q}` : ''; };
