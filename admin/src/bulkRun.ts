// UX 50: bulk actions everywhere: look at the list first, then see which failed and why, and try only those again. Pure; test/uxLane5.test.ts.
export type BulkAnswer = { done?: string[]; failed?: Record<string, string> };
export type BulkOutcome = { done: string[]; failed: { id: string; reason: string }[] };
/** What the server answered for these ids. An id it did not name at all counts as failed: nothing is assumed done. */
export function outcome(ids: string[], a: BulkAnswer): BulkOutcome {
  const done = (a.done ?? []).filter(x => ids.includes(x)); const f = a.failed ?? {};
  return { done, failed: ids.filter(x => !done.includes(x)).map(id => ({ id, reason: f[id] ?? 'No answer for this one' })) };
}
/** After "Retry failed only": what was done before stays done; only the retried ones change. */
export const merge = (before: BulkOutcome, again: BulkOutcome): BulkOutcome =>
  ({ done: [...before.done, ...again.done.filter(x => !before.done.includes(x))], failed: again.failed });
