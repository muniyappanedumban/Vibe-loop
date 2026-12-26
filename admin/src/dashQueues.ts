// UX 58: the first page counts every work queue this staff member may open, and says in red what can't wait. The list of queues, their names and their
// pages come from the server (backend/app/work_meta.py). Pure; test/uxLane5.test.ts.
export type WorkRow = { key: string; name: string; page: string; n: number };
type O = { work?: WorkRow[]; critical?: Record<string, number> };
const REDS: Record<string, string> = { incidents: 'incidentsSerious', alerts: 'alertsUrgent', tickets: 'ticketsUrgent', privacy: 'privacyLate', breaches: 'breachesLate' };
/** The queues with something in them, in the server's order (people's safety first), the ones with something critical marked; and the empty ones. */
export function queueRows(o: O): { waiting: (WorkRow & { bad: boolean })[]; empty: WorkRow[]; total: number } {
  const all = o.work ?? []; const waiting = all.filter(q => q.n > 0).map(q => ({ ...q, bad: (o.critical?.[REDS[q.key] ?? ''] ?? 0) > 0 }));
  return { waiting, empty: all.filter(q => q.n <= 0), total: waiting.reduce((s, q) => s + q.n, 0) };
}
/** What needs someone now, in plain words, and the page to open. Empty: nothing critical. */
export function criticalLines(o: O, stopsOn: number, serverOk: boolean | null): { text: string; to?: string }[] {
  const c = o.critical ?? {}; const out: { text: string; to?: string }[] = [];
  const say = (n: number, to: string, one: string, many: string) => { if (n > 0) out.push({ text: `${n} ${n === 1 ? one : many}.`, to }); };
  if (serverOk === false) out.push({ text: 'The server did not answer its health check.', to: 'health' });
  say(stopsOn, 'flags', 'emergency stop is on', 'emergency stops are on');
  say(c.inDanger ?? 0, 'shop', 'person asked for help in danger', 'people asked for help in danger');
  say(c.alertsUrgent ?? 0, 'safetydesk', 'urgent safety alert waits', 'urgent safety alerts wait');
  say(c.incidentsSerious ?? 0, 'incidents', 'serious incident is open', 'serious incidents are open');
  say(c.breachesLate ?? 0, 'breaches', 'data leak was not reported within 72 hours', 'data leaks were not reported within 72 hours');
  say(c.privacyLate ?? 0, 'privacy', 'privacy request is past its date', 'privacy requests are past their date');
  say(c.ticketsUrgent ?? 0, 'speakup', 'urgent support ticket waits', 'urgent support tickets wait');
  return out;
}
