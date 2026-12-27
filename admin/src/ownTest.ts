/** The ₹1 test of the company's own UPI ID (backend pay_own_test.py): where it stands, from what the server says. */
export type OwnTestView = { amount: number; can: boolean; locked: boolean; stopped: boolean; test: null | { orderId: string; amount: number; at: number; status: string; utr?: string | null; check?: string | null; paidAt?: number | null; back: number; coming: number; upiId?: string; payee?: string; until?: number; picture?: string } };
export type Step = 'none' | 'pay' | 'check' | 'again' | 'paid' | 'back' | 'over';
export function testStep(d: OwnTestView): Step {
  const t = d.test; if (!t) return 'none';
  if (t.status === 'refunded' || (t.status === 'paid' && t.back >= t.amount)) return 'back';
  if (t.status === 'paid') return 'paid';
  if (t.check === 'waiting') return 'check';
  if (t.status !== 'created') return 'over';
  return t.check === 'refused' ? 'again' : 'pay';
}
