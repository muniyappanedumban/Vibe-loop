/** What the server really does when an emergency stop is taken off (main.py kv_put + makerchecker.stop_off / gate "fee").
 *  Putting a stop on never waits. Taking one off: the owner alone, or anyone else with a second person. While approvals for the
 *  money switches (enabled + feeSwitches) are on, publishing, payouts and AI generation wait for a second person for the owner too. */
export const FEE_STOPS = ['publishing', 'payouts', 'ai_generation'];
export type ApprovalRules = { enabled?: unknown; feeSwitches?: unknown } | null | undefined;
export const feeWaits = (r: ApprovalRules) => !!r && r.enabled === true && r.feeSwitches === true;
export function stopNote(r: ApprovalRules): string {
  const base = 'Putting a stop on asks you to confirm and works at once. ';
  if (r === null || r === undefined) return base + 'Taking a stop off may need a second person in Approvals; the server decides.';
  return base + (feeWaits(r)
    ? 'Taking off Stop all publishing, Stop payouts or Stop AI generation always waits for a second person in Approvals, also for the owner. Any other stop: the owner alone, or a second person for everyone else.'
    : 'Taking a stop off: the owner alone, or a second person in Approvals for everyone else.');
}
/** Keys of the stops that have a request to take them off waiting in Approvals. */
export function waitingStops(reqs: { target?: string; payload?: unknown }[] | null | undefined): string[] {
  const out: string[] = [];
  for (const q of reqs ?? []) { const k = (q?.payload as { key?: unknown } | null)?.key;
    if ((q?.target === 'kill.off' || q?.target === 'kill.switch') && typeof k === 'string' && !out.includes(k)) out.push(k); }
  return out;
}
