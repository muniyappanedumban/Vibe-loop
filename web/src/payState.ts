// What became of a payment, on the website: the server's own phase, heading and sentence (backend/app/pay_words.py), so the website, the app and the page a bank sends
// people back to say one thing. Pure, tested in test/payState.test.ts.
export type Direct = { intent?: string; upiId?: string; payee?: string; accounts?: { id: string; upiId: string; name: string }[]; amount?: number; utr?: string | null };
export type Seen = { id: string; kind?: string; at?: number; word?: string; label?: string; status: string; amount: number; canRetry?: boolean; phase?: string; title?: string; say?: string; back?: { done: number; coming: number }; direct?: Direct; /** nothing was paid for it so far, and it can be stopped */ canCancel?: boolean; credits?: boolean };

const OPEN = ['unpaid', 'checking', 'utr', 'utr_refused', 'late', 'unsure'], BACK = ['part_back', 'back', 'taken_back'];
const OLD: Record<string, string> = { paid: 'paid', failed: 'failed', refunded: 'back', cancelled: 'cancelled', expired: 'expired' };
/** null: this sign-in can't read the order (a company sign-in); the wallet will tell. */
export const phaseOf = (o: Seen | null): string => o?.phase ?? (o ? OLD[o.status] ?? (o.canRetry ? 'unpaid' : 'checking') : 'checking');
/** No answer yet: the page looks again by itself. */
export const stillOpen = (o: Seen | null, credited: boolean): boolean => !credited && OPEN.includes(phaseOf(o));
export const startsAgain = (o: Seen | null): boolean => ['late', 'failed', 'expired', 'cancelled', 'owed'].includes(phaseOf(o));
/** Our own UPI ID: the code to pay, or the form to send the right number again. */
export const upiToPay = (o: Seen | null): boolean => !!o?.direct?.intent && ['unpaid', 'utr_refused'].includes(phaseOf(o));

/** What was paid for plans, for the plan's own page: money that came, also when it went back later. An older server sends every kind. */
export const planRows = (all: Seen[]): Seen[] => all.filter(o => o.kind === 'subscription' && ['paid', 'part_back', 'back', 'taken_back'].includes(phaseOf(o)));
export const hasReceipt = (o: Seen): boolean => ['paid', 'part_back', 'back'].includes(phaseOf(o));

/** credited: the ad wallet itself says the money is there. That it is paid is never read from the address of the page or from the bank's page. */
export function words(o: Seen | null, credited: number | null, rupees: (paise: number) => string): { title: string; say: string } {
  const p = phaseOf(o);
  if (credited !== null && !BACK.includes(p)) return { title: 'Payment confirmed', say: `${rupees(credited)} was added to your ad wallet.` };
  if (p === 'paid' && o) return { title: 'Payment confirmed', say: o.kind === 'ad_topup' || !o.kind ? `${rupees(o.amount)} is confirmed. Your wallet updates in a moment.` : o.credits && o.say ? o.say : `We have received ${rupees(o.amount)} for ${o.label ?? 'this'}.` };
  if (o?.title && o.say) return { title: o.title, say: o.say };
  if (startsAgain(o)) return { title: 'Payment failed', say: 'This payment did not go through and we received no money for it. If your account shows the money as taken, your bank normally puts it back by itself in 5 to 7 working days.' };
  return { title: 'Waiting for the bank', say: 'We add the money as soon as the bank confirms it. Don’t pay again now. Tap Check again in a minute.' };
}
