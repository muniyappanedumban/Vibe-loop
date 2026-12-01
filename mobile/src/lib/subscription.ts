// R44 #1 subscriptions: the app's view of GET /me/subscription (routes_subs.sub_json). Pure, so it is tested.
// Renewal payments stay closed in release 1 (first_release.payments_closed): the app never offers "Renew".
export type Sub = { planId: string; planName: string; status: string; renewsAt: number; cancelAtPeriodEnd: boolean; graceUntil?: number | null; pendingPlan?: { id: string; name: string } | null };
export type SubAction = 'cancel' | 'resume' | 'change';
export function subView(s: Sub | null | undefined, when: (t: number) => string): { title: string; line: string; actions: SubAction[]; endsNow?: boolean } | null {
  if (!s) return null;
  if (s.status === 'past_due') return { title: `${s.planName} · payment due`, line: s.graceUntil ? `Your perks stay until ${when(s.graceUntil)}` : 'Your perks stay for a short grace period', actions: ['cancel'], endsNow: true };   // routes_subs.cancel: past due ends at once
  if (s.status !== 'active') return null;
  if (s.cancelAtPeriodEnd) return { title: `${s.planName} · ends ${when(s.renewsAt)}`, line: 'Cancelled: your perks stay until then. Resume to keep it.', actions: ['resume'] };
  const next = s.pendingPlan ? ` · changes to ${s.pendingPlan.name} then` : '';
  return { title: `${s.planName} · active`, line: `Renews ${when(s.renewsAt)}${next}`, actions: ['cancel', 'change'] };
}
