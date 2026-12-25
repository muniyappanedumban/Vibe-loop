import { date } from './locale';
import { count } from './plural';
/** Tip jar, pause, refund policy and gifts, in words and checks. No imports (test/earnTools.test.ts). Amounts are paise. */
export type Jar = { title: string; goal: number; loopId?: string | null; openedAt?: number; raised: number; percent: number; reached: boolean };
export type JarAnswer = { jar: Jar | null; paused: boolean; refundPolicy: { days: number; text: string; note?: string } | null };
export type Gift = { id: string; name: string; icon: string; price: number; animation?: string; active?: boolean };
export type GiftRow = { id: string; gift: Gift | null; from: string; to: string; message: string; amount: number; at: number };
export const rupees = (p: number): string => (Number.isFinite(p) ? '₹' + (p / 100).toLocaleString('en-IN', { minimumFractionDigits: p % 100 ? 2 : 0, maximumFractionDigits: 2 }) : '₹?');
export const paiseOf = (s: string): number | null => { const t = s.trim().replace(/^₹\s*/, ''); if (!/^(\d{1,7}|\d{1,3}(,\d{2,3})+)(\.\d{1,2})?$/.test(t)) return null; const [r, p = ''] = t.replace(/,/g, '').split('.'); return Number(r) * 100 + Number((p + '00').slice(0, 2)); };
export function jarReady(title: string, goal: string): { ok: true; body: { title: string; goal: number } } | { ok: false; say: string } {
  const t = title.trim(), g = paiseOf(goal); if (!t || t.length > 80) return { ok: false, say: 'Say what it is for, in 1 to 80 letters' };
  if (g === null) return { ok: false, say: 'Type the goal in rupees, for example 5000' }; return g < 100 || g > 100_000_000 ? { ok: false, say: `The goal can be ${rupees(100)} to ${rupees(100_000_000)}` } : { ok: true, body: { title: t, goal: g } };
}
export const jarLine = (j: Jar): string => `${rupees(j.raised)} of ${rupees(j.goal)}${j.reached ? ', reached' : ''}`;
export const barWidth = (j: Pick<Jar, 'percent'>): number => Math.max(0, Math.min(100, Number.isFinite(j.percent) ? Math.round(j.percent) : 0));
/** Exactly what the server does: a pause stops new tips (and hides the jar). It doesn't stop gifts, memberships or sales. */
export const PAUSE = 'New tips to you are refused and your tip jar is hidden until you take this back. Gifts, memberships and the shop aren’t stopped by it. Money already paid stays as it is.';
export function policyReady(days: string, text: string): { ok: true; body: { days: number; text: string } } | { ok: false; say: string } { const d = days.trim(); if (!/^\d{1,2}$/.test(d) || Number(d) > 30) return { ok: false, say: 'Days: a whole number from 0 to 30' }; const t = text.trim(); return t.length > 600 ? { ok: false, say: 'At most 600 letters' } : { ok: true, body: { days: Number(d), text: t } }; }
export const policyLine = (p: { days: number; text: string } | null): string => (!p ? 'LoopVib’s refund rules apply.' : `${p.days === 0 ? 'No refunds by the creator’s own rule.' : `The creator’s own rule: refunds within ${count(p.days, 'day', 'days')}.`}${p.text ? ' ' + p.text : ''} LoopVib’s own refund rules always apply as well.`);
export const day = (ms: unknown): string => (typeof ms === 'number' && ms > 0 && !Number.isNaN(new Date(ms).getTime()) ? date(new Date(ms), { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'Asia/Kolkata' }) : '');
export const giftLine = (g: GiftRow): string => `${g.gift?.name ?? 'A gift that is gone'} · ${rupees(g.amount)}${day(g.at) ? ' · ' + day(g.at) : ''}`;
/** A gift is paid before it is sent: asked once more, with the price in the question. */
export const askGift = (g: Gift, to: string): string => `Send ${g.name} to ${to} for ${rupees(g.price)}? You pay first; it is sent when the payment is confirmed.`;
export const message = (s: string): string => s.trim().slice(0, 140);
export type TipRow = { orderId: string; from: string; to: string; amount: number; note: string | null; status: string; at: number | null };
export const tipLine = (t: TipRow): string => `${rupees(t.amount)}${day(t.at) ? ' · ' + day(t.at) : ''}${t.status === 'refunded' ? ' · refunded' : ''}`;
