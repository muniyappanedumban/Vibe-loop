/** Whose data is this? One helper for every store (test/accountScope.test.ts, test/real/). No imports, so nothing can import in a circle.
 *  A scope is taken when work starts; same(scope) says whether its answer still counts. The number also catches A → B → A. */
export type Scope = { account: string | null; n: number };
let account: string | null = null, n = 0; const leavers = new Set<() => void>();
export const scope = (): Scope => ({ account, n });
export const same = (s: Scope): boolean => s.account === account && s.n === n;
/** Runs synchronously BEFORE another account becomes active: empty what belongs to the one that is leaving. */
export const onLeave = (fn: () => void): (() => void) => { leavers.add(fn); return () => { leavers.delete(fn); }; };
/** Every change of the active account goes through here; `apply` sets activeId. The same account again (a renewed token) leaves nothing. */
export function moveTo(id: string | null, apply: () => void): void {
  if (id !== account) { n++; account = id; for (const fn of [...leavers]) try { fn(); } catch { /* one store must not keep another's data alive */ } }
  apply();
}
