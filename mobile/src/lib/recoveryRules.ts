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


// UX lane 1 kept place (features.keptPlace, OFF): a screen's filters, sort, search words and scroll, per person, on this phone.
export type KeptVal = string | number | boolean;
export type Kept = { v?: Record<string, KeptVal>; y?: number; at: number };
export const KEPT_MS = 7 * 86_400_000;   // a place not visited for a week starts fresh
export const KEPT_MAX = 40;              // screens kept per person; the oldest goes first
export const keptKey = (who: string) => `vl.kept.${who}`;
/** Pure: what was saved, cleaned. Old, broken or odd entries are left out; never more than KEPT_MAX screens. */
export function readKept(raw: string | null | undefined, now: number): Record<string, Kept> {
  let o: any; try { o = JSON.parse(raw || '{}'); } catch { return {}; }
  if (!o || typeof o !== 'object' || Array.isArray(o)) return {};
  const rows = Object.entries(o).filter(([k, x]: [string, any]) => k.length <= 80 && x && typeof x.at === 'number' && now - x.at < KEPT_MS && now - x.at > -60_000)
    .map(([k, x]: [string, any]) => [k, { at: x.at, ...(typeof x.y === 'number' && x.y > 0 ? { y: Math.round(x.y) } : {}),
      ...(x.v && typeof x.v === 'object' && !Array.isArray(x.v) ? { v: Object.fromEntries(Object.entries(x.v).filter(([, y]) => ['string', 'number', 'boolean'].includes(typeof y) && String(y).length <= 200)) as Record<string, KeptVal> } : {}) }] as [string, Kept])
    .sort((a, b) => b[1].at - a[1].at).slice(0, KEPT_MAX);
  return Object.fromEntries(rows);
}
/** Pure: the screen's view from what was kept. Only the screen's own keys, and only a value of the same kind as its start value. */
export function keptState<T extends Record<string, KeptVal>>(start: T, saved: Kept | undefined): T {
  const v = saved?.v; if (!v) return start;
  const out: Record<string, KeptVal> = { ...start };
  for (const k of Object.keys(start)) if (k in v && typeof v[k] === typeof start[k]) out[k] = v[k];
  return out as T;
}
/** Pure: whether the view differs from how the screen starts (then a Reset link shows). */
export const changedView = (start: Record<string, KeptVal>, view: Record<string, KeptVal>) => Object.keys(start).some(k => view[k] !== start[k]);
/** Pure: what may be written down. Keys asked not to be kept (a private search) go back to the start value. */
export const toKeepView = <T extends Record<string, KeptVal>>(start: T, view: T, notKept: string[] = []): T => ({ ...view, ...Object.fromEntries(notKept.filter(k => k in start).map(k => [k, start[k]])) });
