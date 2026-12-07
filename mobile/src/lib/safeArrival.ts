/** What the Safe Arrival screen may say. A promise of safety is said only as far as the server's answer carries it (alerts = watchers an alert can be sent to now; warning when that
 *  is nobody; told = who the push service has taken the alert for). An older server sends none of it: then nothing is claimed. Why somebody can't be reached is never said: it would tell of a block.
 *  No phone in here (test/safeArrival.test.ts): the screen gives the translations (words). */
export type Arrival = { status: string; watchers: unknown[]; alerts?: number; warning?: string | null; told?: number | null; alarmed?: boolean | null };
let $t = (_key: string, english: string): string => english;
export const words = (f: (key: string, english: string) => string): void => { $t = f; };
const put = (s: string, v: Record<string, number | undefined>) => s.replace(/\{(\w+)\}/g, (_, k) => String(v[k] ?? ''));
/** The server doesn't say who was told. Nobody loses an alarm by a comforting sentence. */
export const notConfirmed = () => $t("app.lib.safeArrival.not_confirmed", "Whether your watchers were told couldn’t be confirmed. Call them yourself if you need help.");
export type Reach = 'unknown' | 'nobody' | 'some' | 'all';
export const reach = (a: Arrival): Reach => (typeof a.alerts !== 'number' ? (a.warning ? 'nobody' : 'unknown') : a.alerts <= 0 || a.warning ? 'nobody' : a.alerts < a.watchers.length ? 'some' : 'all');
export const title = (a: Arrival): string => {
  const r = reach(a); if (a.status !== 'alerted') return r === 'nobody' ? $t("app.lib.safeArrival.active_nobody", "ACTIVE, BUT NOBODY WILL BE ALERTED") : $t("app.lib.safeArrival.active", "ACTIVE");
  return r === 'nobody' ? $t("app.lib.safeArrival.overdue_nobody", "OVERDUE, NOBODY CAN BE REACHED") : $t("app.lib.safeArrival.overdue", "OVERDUE");   // alerts is who can be reached NOW, not who was told: nothing is claimed about the past
};
/** While an alarm runs, from what the server says it SENT (told; never from who could be reached now). 0 is a warning, never silence; unknown says so. */
export const toldLine = (a: Arrival): string => (typeof a.told === 'number' && Number.isInteger(a.told) && a.told > 0 ? put($t("app.lib.safeArrival.told", "We sent an alert to {n} of your watchers. If you need help now, call 112."), { n: a.told })
  : a.told === 0 ? $t("app.lib.safeArrival.told_nobody", "Nobody could be told yet. Call someone if you need help, or 112.") : notConfirmed());
/** The line under it; null when there is nothing to warn of. */
export const warn = (a: Arrival): string | null => {
  const r = reach(a); if (r === 'nobody') return a.status === 'alerted' ? $t("app.lib.safeArrival.none_now", "None of your watchers can be reached. Call someone yourself if you need help.") : $t("app.lib.safeArrival.none", "None of your watchers can be reached, so nobody hears of it if you don’t check in. Choose someone else.");
  if (a.status === 'alerted') return toldLine(a);
  return r === 'some' ? put($t("app.lib.safeArrival.some", "An alert can reach {n} of your {all} watchers. You can choose others."), { n: a.alerts, all: a.watchers.length }) : null;
};
export type Action = 'start' | 'arrived' | 'extend' | 'cancel';
/** Said after the server's answer to that action. bad: shown as a warning, not as a success. The check-in is calm only if the server says no alarm had been raised (alarmed === false). */
export const said = (action: Action, a: Arrival): { text: string; bad: boolean } => {
  const r = reach(a); const nobody = r === 'nobody'; const ok = (text: string) => ({ text, bad: false }), bad = (text: string) => ({ text, bad: true });
  if (action === 'start') return nobody ? bad($t("app.lib.safeArrival.started_nobody", "Started, but nobody will be alerted: none of them can be reached")) : ok(r === 'some' ? put($t("app.lib.safeArrival.started_some", "Started. An alert can reach {n} of {all}"), { n: a.alerts, all: a.watchers.length }) : $t("app.lib.safeArrival.started", "Safe Arrival started"));
  if (action === 'extend') return nobody ? bad($t("app.lib.safeArrival.extended_nobody", "Extended, but nobody will be alerted")) : ok($t("app.lib.safeArrival.extended", "Extended"));
  if (action === 'arrived') return ok(a.alarmed === false ? $t("app.lib.safeArrival.safe", "Glad you’re safe") : $t("app.lib.safeArrival.safe_not_told", "Glad you’re safe. Whether your watchers were told couldn’t be confirmed. Call them if they are waiting."));
  return ok($t("app.lib.safeArrival.cancelled", "Cancelled"));
};
/** No answer: nobody knows. Never "started", never "your people know". */
export const lost = (action: Action): string => (action === 'start' ? $t("app.lib.safeArrival.lost_start", "We couldn’t confirm that it started. Don’t count on it: check below or try again.")
  : action === 'arrived' ? $t("app.lib.safeArrival.lost_arrived", "We couldn’t confirm your check-in. Your watchers may still be alerted: try again.")
  : action === 'extend' ? $t("app.lib.safeArrival.lost_extend", "We couldn’t confirm the extra time. Your watchers may be alerted at the earlier time.")
  : $t("app.lib.safeArrival.lost_cancel", "We couldn’t confirm the cancellation. Your watchers may still be alerted."));
