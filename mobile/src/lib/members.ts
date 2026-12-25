import { date } from './locale';
import { count, plural } from './plural';
/** Memberships of a creator, in words and checks. No imports (test/members.test.ts). Amounts are paise. Nothing renews by itself. */
export type Tier = { id: string; creatorId: string; name: string; price: number; perks: string[]; active: boolean; members?: number; joined?: boolean; /** longer times the creator offers now (memberTerms) */ terms?: { days: number; price: number }[] };
export type Mine = { id: string; creatorId: string; tier: Tier | null; status: string; renewsAt: number };
export type Member = { memberId: string; handle: string; tierId: string; status: string; renewsAt: number; since: number };
export const MIN = 1000, MAX = 10_000_000, PERKS = 8, PERK = 80;
export const rupees = (p: number): string => (Number.isFinite(p) ? '₹' + (p / 100).toLocaleString('en-IN', { minimumFractionDigits: p % 100 ? 2 : 0, maximumFractionDigits: 2 }) : '₹?');
/** "99", "99.5", "1,499.00" → paise; anything else is nothing, never a guess. */
export const paiseOf = (s: string): number | null => { const t = s.trim().replace(/^₹\s*/, ''); if (!/^(\d{1,7}|\d{1,3}(,\d{2,3})+)(\.\d{1,2})?$/.test(t)) return null; const [r, p = ''] = t.replace(/,/g, '').split('.'); return Number(r) * 100 + Number((p + '00').slice(0, 2)); };
export type Draft = { name: string; price: string; perks: string };
export function ready(d: Draft): { ok: true; body: { name: string; price: number; perks: string[] } } | { ok: false; say: string } {
  const name = d.name.trim(), price = paiseOf(d.price), perks = d.perks.split('\n').map(x => x.trim()).filter(Boolean);
  if (name.length < 2 || name.length > 40) return { ok: false, say: 'The name needs 2 to 40 letters' };
  if (price === null) return { ok: false, say: 'Type the price in rupees, for example 99' };
  if (price < MIN || price > MAX) return { ok: false, say: `The price can be ${rupees(MIN)} to ${rupees(MAX)} for 30 days` };
  if (perks.length > PERKS) return { ok: false, say: `At most ${PERKS} perks, one per line` };
  if (perks.some(x => x.length > PERK)) return { ok: false, say: `A perk can have ${PERK} letters` };
  return { ok: true, body: { name, price, perks } };
}
export const day = (ms: unknown): string => (typeof ms === 'number' && ms > 0 && !Number.isNaN(new Date(ms).getTime()) ? date(new Date(ms), { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'Asia/Kolkata' }) : 'an unknown date');
export const says = (m: Pick<Mine, 'status' | 'renewsAt'>, now: number): string => (m.status === 'active' && m.renewsAt > now ? `Paid until ${day(m.renewsAt)}. It isn’t renewed by itself.` : m.status === 'cancelled' && m.renewsAt > now ? `Cancelled. You keep it until ${day(m.renewsAt)}.` : `Ended on ${day(m.renewsAt)}.`);
export const canCancel = (m: Mine, now: number): boolean => m.status === 'active' && m.renewsAt > now;
/** What changing a price does, said before it is saved. */
export const priceWords = (from: number, to: number): string | null => (from === to ? null : `New members pay ${rupees(to)}. Members you have now keep what they paid for until it ends, then ${rupees(to)} applies if they renew.`);
export const offWords = (n: number): string => `Nobody new can join it.${n > 0 ? ` Your ${count(n, 'member', 'members')} ${plural(n, 'keeps', 'keep')} what was paid for until it ends.` : ''}`;
/** May this person make tiers now? Why not, in the server's order. */
export const mayMake = (st: { status?: string; features?: Record<string, boolean>; open?: Record<string, boolean> } | null, on: boolean): string | null => (!on || st?.open?.memberships === false ? 'Memberships are switched off.' : !st ? 'Your Earn status couldn’t be read. Try again.' : st.status === 'pending' ? 'Your application for Earn is being looked at.' : st.status !== 'approved' ? 'Apply for Earn first, then you can offer memberships.' : !st.features?.memberships ? 'Memberships aren’t part of what was approved for you.' : null);

// Longer times and memberships as a present (backend/app/creator_income.py; features.memberTerms, memberGifts, OFF).
export const LENGTHS = [{ days: 90, months: 3, key: 'm3' }, { days: 365, months: 12, key: 'y1' }] as const;
/** Every length that can be bought now, the 30 days first. */
export const lengths = (t: Pick<Tier, 'price' | 'terms'>): { days: number; price: number }[] => [{ days: 30, price: t.price }, ...(t.terms ?? []).filter(x => x.days !== 30 && x.price > 0)];
/** What the creator typed for 3 months and a year; empty = not offered. It never costs more than paying each month. */
export function termsReady(m3: string, y1: string, month: number): { ok: true; body: { m3: number | null; y1: number | null } } | { ok: false; which: 'm3' | 'y1'; most: number } {
  const out: { m3: number | null; y1: number | null } = { m3: null, y1: null };
  for (const l of LENGTHS) { const typed = l.key === 'm3' ? m3 : y1; if (!typed.trim()) continue; const p = paiseOf(typed); if (p === null || p < MIN || p > month * l.months) return { ok: false, which: l.key, most: month * l.months }; out[l.key] = p; }
  return { ok: true, body: out };
}
