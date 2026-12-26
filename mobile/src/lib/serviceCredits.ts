// Service credits: paid in advance for small services (server: service_credits.py, 1 credit = 1 paisa). Read only here. Pure, tested without a phone.
type Say = (key: string, english: string) => string;
export type CreditEntry = { id: number; kind: string; available: number; reserved: number; note?: string; at: number };
export type ServiceCredits = { available: number; reserved: number; frozen: boolean; entries: CreditEntry[] };
export const creditWord = (kind: string, $t: Say): string => ({
  topup: $t('app.svcCredits.topup', 'Bought'), reserve: $t('app.svcCredits.reserve', 'Held for a service'), release: $t('app.svcCredits.release', 'Not held any more'), capture: $t('app.svcCredits.spend', 'Spent'), spend: $t('app.svcCredits.spend', 'Spent'),
  refund: $t('app.svcCredits.refund', 'Taken off, the money goes back to you'), restore: $t('app.svcCredits.restore', 'Given back'), settle: $t('app.svcCredits.settle', 'Your bank took the payment back'), adjust: $t('app.svcCredits.adjust', 'Corrected by our team') } as Record<string, string>)[kind] ?? kind;
/** "+₹50" or "−₹5"; a hold that was spent shows what left the hold. */
export const creditAmount = (e: CreditEntry, money: (paise: number) => string): string => { const n = e.available || e.reserved; return n ? `${n > 0 ? '+' : '−'}${money(Math.abs(n))}` : ''; };
