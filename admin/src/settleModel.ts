// What a payment company paid out to our bank (server: settlements.py and routes_finance_dash.py). Pure, tested in test/settleModel.test.ts.
import { money, paiseOf } from './refundModel';

export type Payout = { id: string; company: string; reference: string; utr: string; paidAt: number; at: number; amount: number; fees: number; feeTax: number; toBank: number; by: string; test: boolean; takenBack: boolean };
export type Waiting = { provider: string; reference: string; gross: number; fees: number; feeTax: number; utr?: string | null; paidAt?: number | null; why: string; seen: number };
export type Month = { month: string; items: Payout[]; more: boolean; total: { amount: number; fees: number; feeTax: number; toBank: number }; notBooked: Waiting[]; last: { at: number; by: string; booked: number; notBooked: number; unreachable: string[] } | null };
export type Typed = { company: string; reference: string; utr: string; amount: string; fees: string; feeTax: string; day: string };
export const blank = (day: string): Typed => ({ company: 'razorpay', reference: '', utr: '', amount: '', fees: '', feeTax: '', day });
const paise = (s: string): number | null | undefined => (/^0*(\.0*)?$/.test(s.trim()) ? 0 : paiseOf(s));      // nothing typed = no fee
/** '' = it can be written down. */
export function problem(f: Typed, today: string): string {
  const n = paise(f.amount), fee = paise(f.fees), tax = paise(f.feeTax);
  if (f.reference.trim().length < 4) return 'Type the number the payment company gave this payout (4 letters or more).';
  if (!n) return 'Type the amount before the fees, in rupees.';
  if (fee === null || fee === undefined || tax === null || tax === undefined) return 'Type the fees and the GST on them in rupees, or leave them empty.';
  if (fee + tax >= n) return 'The fees can’t be as big as the amount.';
  return !f.day || f.day > today ? 'Choose the day the bank got it.' : '';
}
export const toBank = (f: Typed): number => (paise(f.amount) ?? 0) - (paise(f.fees) ?? 0) - (paise(f.feeTax) ?? 0);
export const body = (f: Typed) => ({ provider: f.company, reference: f.reference.trim(), utr: f.utr.trim(), amount: paise(f.amount) ?? 0, fees: paise(f.fees) ?? 0, feeTax: paise(f.feeTax) ?? 0, day: f.day });
export const whyWaiting = (w: Pick<Waiting, 'why'>): string => (w.why === 'bad amounts' ? 'The fees are not smaller than the amount. Look at it on the payment company’s own page.' : 'It is more than the payments in our books add up to, so a payment is missing here. Find it in the Payment monitor and check it again.');
export const doneSay = (r: { duplicate?: boolean; toBank?: number }): string => (r.duplicate ? 'This payout was in the books already. Nothing was changed.' : `Written down: ${money(r.toBank ?? 0)} came to our bank.`);
