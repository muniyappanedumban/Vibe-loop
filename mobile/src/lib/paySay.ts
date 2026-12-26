// What became of a payment, in the app's own languages. The phases and the English words are the server's own (backend/app/pay_words.py; its test compares the two files),
// so the app, the website, the hosted pages and RAJI say one thing about one payment. Pure, so it is tested without a phone.
type Say = (key: string, english: string) => string;
export type Phase = 'unpaid' | 'checking' | 'utr' | 'utr_refused' | 'late' | 'unsure' | 'paid' | 'part_back' | 'back' | 'failed' | 'expired' | 'cancelled' | 'owed' | 'taken_back';
export type Told = { id: string; amount: number; status?: string; phase?: string | null; title?: string; say?: string; word?: string; canRetry?: boolean; statusNote?: string | null; back?: { done: number; coming: number } | null; /** paid with service credits */ credits?: boolean };

const ALL: Phase[] = ['unpaid', 'checking', 'utr', 'utr_refused', 'late', 'unsure', 'paid', 'part_back', 'back', 'failed', 'expired', 'cancelled', 'owed', 'taken_back'];
const known = (x: unknown): x is Phase => ALL.includes(x as Phase);
/** The server's phase. A server from before phases: worked out from its status, never better than what it said. */
export function phaseOf(o: Pick<Told, 'status' | 'phase' | 'canRetry' | 'statusNote'>): Phase {
  if (known(o.phase)) return o.phase;
  if (o.status === 'pending') return o.canRetry ? 'unpaid' : o.statusNote ? 'unsure' : 'checking';
  return ({ paid: 'paid', refunded: 'back', failed: 'failed', expired: 'expired', cancelled: 'cancelled' } as Record<string, Phase>)[o.status ?? ''] ?? 'unsure';
}
/** The page still waits for an answer: it looks again by itself. */
export const stillOpen = (p: Phase): boolean => ['unpaid', 'checking', 'utr', 'utr_refused', 'late', 'unsure'].includes(p);
/** Nothing was bought and nothing is open: the person can start again. */
export const startsAgain = (p: Phase): boolean => ['late', 'failed', 'expired', 'cancelled', 'owed'].includes(p);
export const wasPaid = (p: Phase): boolean => ['paid', 'part_back', 'back', 'taken_back'].includes(p);
export const wentWrong = (p: Phase): boolean => ['failed', 'expired', 'late', 'utr_refused'].includes(p);

export const payTitle = (p: Phase, $t: Say): string => ({
  unpaid: $t('app.paySay.unpaid', 'Not paid yet'), checking: $t('app.paySay.checking', 'Waiting for the bank'), utr: $t('app.paySay.utr', 'We are checking your UTR'), utr_refused: $t('app.paySay.utr_refused', "We couldn't find this payment"),
  late: $t('app.paySay.late', 'The time to pay is over'), unsure: $t('app.paySay.unsure', "We couldn't confirm this payment"), paid: $t('app.paySay.paid', 'Payment successful'), part_back: $t('app.paySay.part_back', 'Paid, and part of it given back'),
  back: $t('app.paySay.back', 'Money given back'), failed: $t('app.paySay.failed', 'Payment failed'), expired: $t('app.paySay.late', 'The time to pay is over'), cancelled: $t('app.paySay.cancelled', 'Payment cancelled'), owed: $t('app.paySay.owed', 'Cancelled, your money goes back'), taken_back: $t('app.paySay.taken_back', 'Your bank took this payment back') })[p];
/** The same in a list, next to the date. */
export const payShort = (p: Phase, $t: Say): string => ({
  unpaid: $t('app.paySay.unpaid', 'Not paid yet'), checking: $t('app.paySay.checking', 'Waiting for the bank'), utr: $t('app.paySay.s_utr', 'Checking your UTR'), utr_refused: $t('app.paySay.s_utr_refused', 'UTR not found'),
  late: $t('app.paySay.s_late', 'Time is over'), unsure: $t('app.paySay.s_unsure', 'Not confirmed'), paid: $t('app.paySay.s_paid', 'Paid'), part_back: $t('app.paySay.s_part_back', 'Paid, part given back'),
  back: $t('app.paySay.back', 'Money given back'), failed: $t('app.paySay.s_failed', 'Failed'), expired: $t('app.paySay.s_late', 'Time is over'), cancelled: $t('app.paySay.s_cancelled', 'Cancelled'), owed: $t('app.paySay.s_owed', 'Cancelled, money goes back'), taken_back: $t('app.paySay.s_taken_back', 'Taken back by the bank') })[p];
/** What it means for the person. {id}: the number of the payment; {amount}, {back}: money, written by the caller. */
const says = (p: Phase, $t: Say): string => ({
  unpaid: $t('app.paySay.l_unpaid', "We have received no money for this yet. If you have just paid, give the bank a minute and tap Check again. If you closed the payment page, open it again. One payment can't be taken twice."),
  checking: $t('app.paySay.l_checking', "We don't know yet whether your payment went through, and we keep asking. Don't pay again now. This page changes by itself when the answer comes."),
  utr: $t('app.paySay.l_utr', "Our team looks for this UTR in the bank statement. What you paid for opens by itself when the money is found. Don't pay again. You can close this page."),
  utr_refused: $t('app.paySay.l_utr_refused', 'No money came to our bank account with the UTR you sent. Look at the 12 digits in your UPI app and send them again. If your account shows the money as taken, write to us with the number {id}.'),
  late: $t('app.paySay.l_late', "This payment page has closed. If you didn't pay, you can start again. If you did pay, tap Check again. If this page still says the same after that, write to us with the number {id}: our team finds the payment or sends the money back."),
  unsure: $t('app.paySay.l_unsure', 'We asked and got no clear answer. If money left your account, write to us with the number {id}: our team checks it, and then completes the order or sends the money back.'),
  paid: $t('app.paySay.l_paid', 'We have received your money.'),
  part_back: $t('app.paySay.l_part_back', '{back} of your {amount} was given back to you. A bank can take 5 to 7 working days to show it.'),
  back: $t('app.paySay.l_back', '{amount} was given back to you. A bank can take 5 to 7 working days to show it.'),
  failed: $t('app.paySay.l_failed', "This payment did not go through and we received no money for it. If your account shows the money as taken, your bank normally puts it back by itself in 5 to 7 working days. If it doesn't, write to us with the number {id}."),
  expired: $t('app.paySay.l_expired', 'Nobody paid before the payment page closed, so nothing was bought. You can start again. If money did leave your account, write to us with the number {id}.'),
  cancelled: $t('app.paySay.l_cancelled', "This payment was stopped and can't be paid any more. If money left your account for it, write to us with the number {id} and we send it back."),
  owed: $t('app.paySay.l_owed', 'This payment was cancelled, but your money reached us. All of what reached us goes back to you, and you do not need to do anything for it. A bank can take 5 to 7 working days to show it.'),
  taken_back: $t('app.paySay.l_taken_back', 'The money is no longer with us, because the bank was asked to take it back. What it paid for can be closed. If that is a mistake, write to us with the number {id}.') })[p];
/** Paid with service credits: no bank is in it, and what is given back is credits again (pay_words.CREDITS). */
const inCredits = (p: Phase, $t: Say): string | undefined => ({
  paid: $t('app.paySay.c_paid', 'Paid with your service credits.'), part_back: $t('app.paySay.c_part_back', '{back} of your {amount} was given back to you as service credits.'), back: $t('app.paySay.c_back', '{amount} was given back to you as service credits.') } as Partial<Record<Phase, string>>)[p];
export const paySay = (o: Told, $t: Say, money: (paise: number) => string): string => ((o.credits && inCredits(phaseOf(o), $t)) || says(phaseOf(o), $t)).replace('{id}', o.id).replace('{amount}', money(o.amount)).replace('{back}', money(o.back?.done ?? 0));

// ---------- what happened to one payment, step by step (GET /me/orders/{id}/history)
const STEP: Record<string, Phase> = { created: 'unpaid', unknown: 'unsure', failed: 'failed', expired: 'expired', voided: 'cancelled', cancelled: 'cancelled', paid: 'paid', partially_refunded: 'part_back', refunded: 'back', chargeback: 'taken_back' };
/** The word for each status the server wrote down. A status with no word for people ("creating") is left out. */
export const stepWords = (steps: { from?: string | null; to: string; at: number }[], $t: Say): { word: string; at: number }[] => steps.flatMap(s => (
  s.to === 'created' && (!s.from || s.from === 'creating') ? [{ word: $t('app.paySay.s_started', 'Started'), at: s.at }] : s.to === 'disputed' ? [{ word: $t('app.paySay.s_disputed', 'Your bank asked for it back'), at: s.at }] : STEP[s.to] ? [{ word: payShort(STEP[s.to], $t), at: s.at }] : []));

// ---------- one line of Transactions: a payment, or money on its way back
export type Line = { id: string; state: string; amount: number | null; phase?: string | null; credits?: boolean };
/** null: an older server, or a line that is no payment; the page keeps its own word for the state. A payment given back in full has a second line for the money
 *  that came back (its state stays "paid"), so the two never say the same. */
export const lineWord = (x: Line, $t: Say): string | null => (x.state === 'paid' && x.phase === 'back' ? $t('app.paySay.s_paid_back', 'Paid, then given back') : x.phase === 'refund_sent' ? $t('app.paySay.back', 'Money given back') : x.phase === 'refund_coming' ? $t('app.paySay.s_coming', 'On its way back to you') : x.phase === 'refund_failed' ? $t('app.paySay.s_not_sent', 'Not sent back yet') : known(x.phase) ? payShort(x.phase, $t) : null);
export const lineSay = (x: Line, $t: Say, money: (paise: number) => string): string | null => (x.phase === 'refund_coming' ? $t('app.paySay.l_coming', 'We are sending this money back to you. A bank can take 5 to 7 working days to show it.')
  : x.phase === 'refund_failed' ? $t('app.paySay.l_not_sent', "Sending this money back didn't work. Our team is on it. You need to do nothing.") : known(x.phase) && x.phase !== 'paid' && x.phase !== 'part_back' && x.amount !== null ? paySay({ id: x.id, amount: x.amount, phase: x.phase, credits: x.credits }, $t, money) : null);

// ---------- a request to get money back (GET /me/refund-requests), and where it stands
export type Asked = { status: string; orderAmount?: number | null; message?: string | null; refund?: { id: string; amount: number; status: string } | null; credits?: boolean };
export const askedSay = (r: Asked, $t: Say): string => ({
  requested: $t('app.paySay.a_requested', 'Our team is looking at it.'), approved: $t('app.paySay.a_approved', 'Approved. The money is on its way back to you.'), refunded: r.credits ? $t('app.paySay.a_credits', 'It is back on your account as service credits.') : $t('app.paySay.a_refunded', 'The money was sent back. A bank can take 5 to 7 working days to show it.'),
  rejected: $t('app.paySay.a_rejected', 'Our team did not approve it.'), failed: $t('app.paySay.l_not_sent', "Sending this money back didn't work. Our team is on it. You need to do nothing.") } as Record<string, string>)[r.status] ?? r.status;
/** "₹33.33 / ₹100" when a part went back. */
export const askedAmount = (r: Asked, money: (paise: number) => string): string => (r.refund && r.orderAmount && r.refund.amount < r.orderAmount ? `${money(r.refund.amount)} / ${money(r.orderAmount)}` : money(r.refund?.amount ?? r.orderAmount ?? 0));
