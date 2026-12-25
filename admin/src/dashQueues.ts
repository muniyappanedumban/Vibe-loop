// UX 58: the first page counts every work queue the staff member may open, and says in red what is critical now. Pure; test/uxLane5.test.ts.
export type QueueRow = { key: string; name: string; to: string; icon: string; n: number; bad?: boolean };
type O = { openReports: number; pendingPayouts: number | null; pendingPrivacy: number; queues?: Record<string, number> };
/** Every queue with its count. A queue the server left out (no right to open it) is not listed. */
export function queueRows(o: O): QueueRow[] {
  const q = o.queues ?? {}; const rows: QueueRow[] = [{ key: 'reports', name: 'Open reports', to: 'moderation', icon: 'moderation', n: o.openReports }];
  if (o.pendingPayouts !== null) rows.push({ key: 'payouts', name: 'Payouts awaiting approval', to: 'payouts', icon: 'payouts', n: o.pendingPayouts });
  rows.push({ key: 'privacy', name: 'Open privacy requests', to: 'privacy', icon: 'privacy', n: o.pendingPrivacy });
  const more: [string, string, string, string][] = [['appeals', 'Appeals waiting', 'appeals', 'abuse'], ['spam', 'Spam flags', 'abuse', 'abuse'], ['scan', 'Files waiting for a safety check', 'scan', 'moderation'],
    ['incidents', 'Active incidents', 'incidents', 'incidents'], ['tickets', 'Support tickets open', 'speakup', 'speakup']];
  for (const [k, name, to, icon] of more) if (typeof q[k] === 'number') rows.push({ key: k, name, to, icon, n: q[k], bad: (k === 'incidents' && (q.incidentsSerious ?? 0) > 0) || (k === 'tickets' && (q.ticketsUrgent ?? 0) > 0) });
  return rows;
}
/** What needs someone now, in plain words. Empty: nothing critical. */
export function criticalLines(o: O, stopsOn: number, serverOk: boolean | null): string[] {
  const q = o.queues ?? {}; const out: string[] = [];
  if (serverOk === false) out.push('The server did not answer its health check.');
  if (stopsOn > 0) out.push(`${stopsOn} emergency ${stopsOn === 1 ? 'stop is' : 'stops are'} on.`);
  if ((q.incidentsSerious ?? 0) > 0) out.push(`${q.incidentsSerious} serious ${q.incidentsSerious === 1 ? 'incident is' : 'incidents are'} open.`);
  if ((q.ticketsUrgent ?? 0) > 0) out.push(`${q.ticketsUrgent} urgent support ${q.ticketsUrgent === 1 ? 'ticket waits' : 'tickets wait'}.`);
  return out;
}
