/** Paying in parts (payParts, OFF; server: pay_parts.py). The server makes the parts; here they are only read. */
export type Part = { n: number; amount: number; due: number; paidAt?: number | null; late?: boolean };
export type Offer = { parts: Part[]; total: number; wait: number };
export type Parts = { id: string; state: 'open' | 'done' | 'ended'; total: number; paid: number; left: number; parts: Part[]; next: { n: number; amount: number; due: number; endsAt: number } | null; canStop: boolean };
const part = (x: any): boolean => !!x && [x.n, x.amount, x.due].every(v => typeof v === 'number' && Number.isFinite(v));
/** Only an offer whose parts add up to the price is shown. */
export const isOffer = (x: any): x is Offer => !!x && Array.isArray(x.parts) && x.parts.length > 1 && x.parts.every(part) && x.parts.reduce((s: number, p: Part) => s + p.amount, 0) === x.total;
export const isParts = (x: any): x is Parts => !!x && typeof x.id === 'string' && ['open', 'done', 'ended'].includes(x.state) && Array.isArray(x.parts) && x.parts.every(part) && typeof x.paid === 'number' && typeof x.left === 'number';
export const partState = (p: Part, x: Parts): 'paid' | 'late' | 'next' | 'later' | 'none' => (p.paidAt ? 'paid' : x.state !== 'open' ? 'none' : p.late ? 'late' : x.next?.n === p.n ? 'next' : 'later');
