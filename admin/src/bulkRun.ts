// UX 50: bulk actions everywhere: look at the list first, then see which failed and why, and try only those again. Pure; test/uxLane5.test.ts, test/bulkEverywhere.test.ts.
/** waits: nothing is changed yet, somebody else decides first (the words for it). */
export type BulkAnswer = { done?: string[]; failed?: Record<string, string>; waits?: string };
export type BulkOutcome = { done: string[]; failed: { id: string; reason: string }[] };
/** What the server answered for these ids. An id it did not name at all counts as failed: nothing is assumed done. */
export function outcome(ids: string[], a: BulkAnswer): BulkOutcome {
  const done = (a.done ?? []).filter(x => ids.includes(x)); const f = a.failed ?? {};
  return { done, failed: ids.filter(x => !done.includes(x)).map(id => ({ id, reason: f[id] ?? 'No answer for this one' })) };
}
/** After "Retry failed only": what was done before stays done; only the retried ones change. */
export const merge = (before: BulkOutcome, again: BulkOutcome): BulkOutcome =>
  ({ done: [...before.done, ...again.done.filter(x => !before.done.includes(x))], failed: again.failed });
/** One after another, for an address that takes one at a time: one that is refused doesn't stop the others. */
export async function oneByOne(ids: string[], send: (id: string) => Promise<unknown>): Promise<BulkAnswer> {
  const done: string[] = [], failed: Record<string, string> = {};
  for (const id of ids) try { await send(id); done.push(id); } catch (e) { failed[id] = e instanceof Error && e.message ? e.message : 'That did not work'; }
  return { done, failed };
}
/** In parts of `most`, for an address that takes only so many at once. A part that is refused as a whole fails with its reason, and the others still go. */
export async function inParts(ids: string[], most: number, send: (ids: string[]) => Promise<BulkAnswer>): Promise<BulkAnswer> {
  const all: BulkAnswer = { done: [], failed: {} }; if (ids.length <= most) return send(ids);
  for (let i = 0; i < ids.length; i += most) { const part = ids.slice(i, i + most);
    try { const a = await send(part); all.done!.push(...(a.done ?? [])); Object.assign(all.failed!, a.failed); if (a.waits) all.waits = a.waits; }
    catch (e) { for (const id of part) all.failed![id] = e instanceof Error && e.message ? e.message : 'That did not work'; } }
  return all;
}
/** The ones that failed, as a file for a table program. A cell that begins like a formula gets a ' in front, so nothing runs when it is opened. */
export const errorFile = (rows: { name: string; id: string; reason: string }[]): string => { const cell = (v: string) => `"${(/^[=+\-@\t\r]/.test(v) ? "'" : '') + v.replace(/"/g, '""')}"`;
  return '\ufeff' + [['Name', 'ID', 'Why it was not changed'], ...rows.map(r => [r.name, r.id, r.reason])].map(l => l.map(cell).join(',')).join('\r\n') + '\r\n'; };
