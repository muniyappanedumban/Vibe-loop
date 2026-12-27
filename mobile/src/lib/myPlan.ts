import { date } from './locale';
/** What a person's plan says, in words. No imports (test/myPlan.test.ts). Here nothing renews by itself: every renewal is paid by the person. The one exception is a plan paid through Google Play (byPlay), which Google renews. */
export type Sub = { id: string; planId: string; planName: string; period: string; status: string; renewsAt: number; cancelAtPeriodEnd: boolean; graceUntil: number | null; pendingPlan: { id: string; name: string } | null; failedRenewals?: number; renewalOrderId?: string | null; renewal?: Renewal | null; entitlements?: { active: boolean; perks: string[] } };
/** Newer server: what the next payment would be. null: it can't be renewed. Missing: an older server, then the plan's own price is shown. */
export type Renewal = { planName: string; period: string; amount: number; currency: string; display: string; opensAt: number | null };
export type Plan = { id: string; name: string; perks: string[]; period: string; price: { amount: number; currency: string; display: string } | null; module?: string };
export type App = 'glow' | 'hush' | 'both';
export const appOf = (p: { module?: string }): App => (p.module === 'glow' || p.module === 'hush' ? p.module : 'both');
/** The apps there are plans for, in one order. Fewer than two: nothing to choose. */
export const appsOf = (ps: { module?: string }[]): App[] => (['glow', 'hush', 'both'] as const).filter(a => ps.some(p => appOf(p) === a));
/** How many of these fall in this month, by the clock in India. */
export const thisMonth = (times: number[], now: number): number => { const m = (t: number) => new Date(t + 19_800_000).toISOString().slice(0, 7); return times.filter(t => m(t) === m(now)).length; };
export const day = (ms: number | null | undefined): string => { if (typeof ms !== 'number' || !Number.isFinite(ms) || ms <= 0) return 'an unknown date'; const d = new Date(ms); return Number.isNaN(d.getTime()) ? 'an unknown date' : date(d, { day: 'numeric', month: 'long', year: 'numeric' }); };
export const every = (p: string): string => { if (p === 'month' || p === 'week' || p === 'year') return `per ${p}`; if (p === 'quarter') return 'for 3 months'; if (p === 'once') return 'once, for good'; const m = /^([1-9]\d{0,3})d$/.exec(p ?? ''); return m ? (m[1] === '1' ? 'for 1 day' : `for ${m[1]} days`) : ''; };
/** A trial ends without a charge: the server says so in its history, not in the plan. */
export const isTrial = (history: { kind: string }[]): boolean => history.some(h => /^trial/.test(h.kind)) && !history.some(h => h.kind === 'renewed' || h.kind === 'renewal_link');
/** Paid through Google Play (play_billing.py): paying, changing and stopping happen there, never here. */
export const byPlay = (s: Sub): boolean => (s as { via?: string }).via === 'play';
export function says(s: Sub, trial = false): { title: string; line: string } {
  if (byPlay(s)) return s.cancelAtPeriodEnd ? { title: 'Ends soon', line: `You stopped it in the app store. Your plan goes on until ${day(s.renewsAt)} and then ends.` } : { title: 'Active', line: `Paid through the app store. It renews it on ${day(s.renewsAt)}; you can stop it there.` };
  if (s.status === 'past_due') return { title: 'Payment needed', line: `The time you paid for is over. Your plan goes on until ${day(s.graceUntil)}; without a payment it ends then.` };
  if (s.cancelAtPeriodEnd) return { title: 'Ends soon', line: `You cancelled. Your plan goes on until ${day(s.renewsAt)} and then ends. Nothing more is charged.` };
  if (s.period === 'once') return { title: 'Active', line: 'You paid once. It doesn’t end and is never charged again.' };
  if (trial) return { title: 'Free trial', line: `It ends on ${day(s.renewsAt)}. Nothing is charged then.` };
  return { title: 'Active', line: `Paid until ${day(s.renewsAt)}. Nothing is taken by itself: you decide whether to renew.` };
}
/** Asked before it is done, and it says exactly what will happen. */
export const cancelWords = (s: Sub): string => (s.status === 'past_due' ? `Your plan ends at once, also the days until ${day(s.graceUntil)}. This can’t be undone.` : `Your plan goes on until ${day(s.renewsAt)}, then it ends. You can take it back until then. Money already paid isn’t returned by this; for that, ask for a refund.`);
export const canCancel = (s: Sub): boolean => !byPlay(s) && s.period !== 'once' && !s.cancelAtPeriodEnd && (s.status === 'active' || s.status === 'past_due');
export const canResume = (s: Sub): boolean => !byPlay(s) && s.cancelAtPeriodEnd && s.status === 'active';
/** Only while payments are on, and only when the server would take it. */
export const canRenew = (s: Sub, payments: boolean): boolean => payments && !byPlay(s) && !s.cancelAtPeriodEnd && (s.status === 'past_due' || s.status === 'active') && (s.period !== 'once' || !!s.pendingPlan);
export type Offer = { open: boolean; line: string; body: Record<string, never> } | null;
/** What paying now would be. The server prices the renewal itself (RenewIn takes only the provider), so nothing about the amount is sent. */
export function offer(s: Sub, payments: boolean, now: number, shown?: Plan | null): Offer {
  if (!canRenew(s, payments) || s.renewal === null) return null;
  const r = s.renewal; if (r === undefined) return { open: true, line: shown?.price && !s.pendingPlan ? `${shown.price.display} ${every(shown.period)}` : '', body: {} };
  if (typeof r !== 'object' || typeof r.amount !== 'number' || typeof r.display !== 'string') return null;
  const line = `${r.planName}, ${r.display} ${every(r.period)}`; return typeof r.opensAt === 'number' && r.opensAt > now ? { open: false, line: `${line}. You can renew from ${day(r.opensAt)}.`, body: {} } : { open: true, line, body: {} };
}
export const others = (s: Sub, plans: Plan[]): Plan[] => byPlay(s) ? [] : plans.filter(p => p.id !== s.planId && p.id !== s.pendingPlan?.id && !!p.price);
export const changeWords = (p: Plan, s: Sub): string => `${p.name}, ${p.price!.display} ${every(p.period)}: from ${s.status === 'past_due' ? 'your next payment' : day(s.renewsAt)}. Until then your plan stays as it is. Nothing is charged now.`;
const WORDS: Record<string, string> = { renewed: 'Renewed', renewal_due: 'Renewal possible', renewal_link: 'Payment begun', past_due: 'Payment needed', cancel_scheduled: 'Cancelled', cancelled: 'Cancelled', resumed: 'Cancelling taken back', plan_change: 'Plan change chosen', expired: 'Ended', trial_ended: 'Free trial ended', given: 'Handed over to you', paused: 'Paused', unpaused: 'Started again', price_moves: 'Told about a new price', admin_extend: 'Extended by LoopVib', admin_cancel_now: 'Ended by LoopVib', admin_reactivate: 'Started again by LoopVib' };
/** The server's own details hold order and plan ids: not for a person to read. */
export const historyWords = (kind: string): string | null => WORDS[kind] ?? null;
export const isSub = (x: any): x is Sub => !!x && typeof x === 'object' && typeof x.planName === 'string' && typeof x.status === 'string' && typeof x.renewsAt === 'number' && typeof x.cancelAtPeriodEnd === 'boolean';
/** planUsage (OFF): a counter that has a limit (server: plan_now.usage). bytes: storage, all of it, not only this month. */
export type Use = { key: string; used: number; limit: number; unit: 'minutes' | 'bytes'; month: boolean };
const gb = (b: number): string => { const g = b / 1073741824; return g >= 10 ? String(Math.round(g)) : g >= 0.1 ? g.toFixed(1) : g > 0 ? '0.1' : '0'; };
/** "12 of 120 minutes", "1.5 of 20 GB". t gives the words; numbers are the server's own. */
export const usedWords = (x: Use, t: (k: string, en: string) => string): string => (x.unit === 'bytes' ? t('app.plan.use_gb', '{a} of {b} GB').replace('{a}', gb(x.used)).replace('{b}', gb(x.limit)) : t('app.plan.use_min', '{a} of {b} minutes').replace('{a}', String(x.used)).replace('{b}', String(x.limit)));
/** How full, 0 to 1, for the bar. */
export const fill = (x: Pick<Use, 'used' | 'limit'>): number => (x.limit > 0 ? Math.max(0, Math.min(1, x.used / x.limit)) : 0);
