// Refunds on the admin's page: what can still go back of a payment, and the next step of each refund. Pure, tested in test/refundModel.test.ts.
export type Way = 'test' | 'gateway' | 'hand';
export type Refund = { id: string; orderId: string; amount: number; reason: string; status: string; providerRef: string | null; requestedBy: string; processedBy: string | null; at: number; processedAt: number | null;
  name?: string; orderAmount?: number; orderStatus?: string; provider?: string; test?: boolean; send?: Way; /** a failed one: the refund that took its place, or 'mistake': it was never meant to go */ again?: string };
/** One payment, read before an amount is typed (GET /admin/money/orders/{id}/back). */
export type Back = { id: string; name: string; amount: number; status: string; paidAt: number | null; provider: string; test: boolean; send: Way; back: number; coming: number; left: number; /** a cancelled payment: what arrived for it all the same */ came?: number };

export const money = (p: number) => '₹' + (p / 100).toLocaleString('en-IN', { minimumFractionDigits: p % 100 ? 2 : 0, maximumFractionDigits: 2 });
/** '' = everything that is left (null). A number that can't be read is never "everything": it is a mistake (undefined). */
export function paiseOf(typed: string): number | null | undefined {
  const s = typed.trim().replace(/,/g, ''); if (!s) return null;
  return /^\d{1,9}(\.\d{1,2})?$/.test(s) && Number(s) > 0 ? Math.round(Number(s) * 100) : undefined;
}
/** What is wrong with the amount, or '' when it can go back. */
export function amountProblem(typed: string, b: Back): string {
  if (b.status !== 'paid' && b.left <= 0 && !(b.status === 'voided' && b.back + b.coming > 0)) return b.status === 'refunded' ? 'All of this payment has gone back already.' : `Only a paid payment can go back. This one is: ${b.status.replace(/_/g, ' ')}.`;
  if (b.left <= 0) return 'Everything has gone back, or is on its way.';
  const p = paiseOf(typed); if (p === undefined) return 'Type the amount in rupees, for example 250 or 99.50.';
  return p !== null && p > b.left ? `Only ${money(b.left)} of this payment can still go back.` : '';
}
/** The button names the sum it writes down, so an empty field is never a surprise. */
export const recordWord = (typed: string, b: Back): string => { const p = paiseOf(typed); return p === undefined ? 'Record a refund' : p === null || p === b.left ? `Record a refund of all ${money(b.left)}` : `Record a refund of ${money(p)}`; };
/** One line about the payment: what it was, what went back, what is left. */
export const backLine = (b: Back): string => [`${b.name}, ${money(b.amount)}`, b.test && 'test payment, no real money', b.back > 0 && `${money(b.back)} has gone back`, b.coming > 0 && `${money(b.coming)} is on its way back`, b.status === 'voided' && b.left > 0 && `cancelled, but ${money(b.came ?? b.amount)} came`, (b.status === 'paid' || b.left > 0) && `${money(b.left)} can still go back`].filter(Boolean).join(' · ');
/** "₹99 of ₹499" for a part; the whole amount alone. */
export const partOf = (r: Refund): string => r.orderAmount && r.amount < r.orderAmount ? `${money(r.amount)} of ${money(r.orderAmount)}` : money(r.amount);
/** The button that sends it, or null: then staff send it by hand and write its number. */
export const sendWord = (r: Refund): string | null => r.status !== 'requested' ? null : r.send === 'test' ? 'Give back (test payment)' : r.send === 'gateway' ? 'Send back now' : null;
/** A failed refund that nothing has replaced: only then is it offered once more, so the same money never goes back twice. */
export const mayRepeat = (r: Refund): boolean => r.status === 'failed' && !r.again && r.orderStatus === 'paid';
/** What staff read under a refund that is not finished. */
export const nextStep = (r: Refund): string => r.status === 'processing' ? (r.providerRef ? 'The payment company is sending it. This changes by itself when it has gone.' : 'No clear answer came, so it may have been sent. Only if the payment company lists it as failed, and always with a second person:')
  : r.status === 'failed' ? (r.again === 'mistake' ? 'Written down by mistake. Nothing was sent.' : r.again ? `Done again with ${r.again}.` : 'No money went back. If it still has to, record it again.') : r.status !== 'requested' ? '' : r.send === 'test' ? '' : r.provider === 'upi_direct' ? 'Send it from the bank or the UPI app, then write its UTR here.' : 'Send it in the payment company’s own page, then write its refund number here.';
