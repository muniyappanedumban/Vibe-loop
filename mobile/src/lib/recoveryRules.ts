// L1776 recovery rules, pure (tested in node: test/recovery.test.ts).
export const SAFE_AFTER = 3;          // starts in a row that never reached "ready"
export const READY_MS = 15_000;       // a start that lives this long counts as good

/** Pure: the tab to open. A deep link wins; then the remembered tab when it is still on the bar. */
export function pickTab(deep: string | undefined, remembered: string | undefined, keys: string[], enabled: boolean): string | undefined {
  if (deep && keys.includes(deep)) return deep;
  return enabled && remembered && keys.includes(remembered) ? remembered : undefined;
}
/** Pure: safe mode after SAFE_AFTER starts in a row that failed. */
export const isSafe = (failedStarts: number, enabled: boolean) => enabled && failedStarts >= SAFE_AFTER;

