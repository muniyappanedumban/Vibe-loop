// One stray error in a tap or a timer used to close the whole app on a phone (React Native's own rule for a release build).
// The error is still reported. The app stays open when it was already running, unless errors keep coming: then it is
// really broken, and closing is the honest answer. Errors while a page is being drawn have their own page (AppErrorBoundary).
export const STAY = { afterMs: 5000, most: 5, withinMs: 10_000 } as const;
export function stayOpen(now: number, startedAt: number, earlier: readonly number[]): boolean {
  return now - startedAt >= STAY.afterMs && earlier.filter(x => now - x < STAY.withinMs).length < STAY.most;
}

/** Android's own reasons that a person sees as "it closed by itself". A swipe away or a normal exit is not one. */
const WHY: Record<number, string> = { 1: 'the app ended itself', 2: 'stopped by a signal', 3: 'phone was out of memory', 4: 'crash in Android code', 5: 'crash in native code', 6: 'not responding', 7: 'could not start', 9: 'used too much of the phone', 12: 'a part it needs stopped', 13: 'stopped by the phone' };
export type LastExit = { at?: number; reason?: number; status?: number; importance?: number; pssMb?: number; rssMb?: number; trace?: string };
/** The line for the crash list, or null: nothing to tell (closed by the person, or stopped while out of sight). */
export function exitLine(x: LastExit | null | undefined, phone = ''): { message: string; stack: string } | null {
  const why = x && WHY[Number(x.reason)]; if (!x || !why || !(Number(x.importance) <= 125)) return null;
  return { message: `Last time the app closed: ${why} (reason ${x.reason}, status ${Number(x.status) || 0}, memory ${Number(x.pssMb) || Number(x.rssMb) || 0} MB)${phone ? ` on ${phone.slice(0, 60)}` : ''}`, stack: String(x.trace ?? '').slice(0, 8000) };
}
