/** Whose data is this? One helper for every store (test/accountScope.test.ts, test/real/). No imports, so nothing can import in a circle.
 *  A scope is taken when work starts; same(scope) says whether its answer still counts. The number also catches A → B → A. */
export type Scope = { account: string | null; n: number };
let account: string | null = null, n = 0; const leavers = new Set<() => void>(), enterers = new Set<(id: string) => void>();
export const scope = (): Scope => ({ account, n });
export const same = (s: Scope): boolean => s.account === account && s.n === n;
/** Runs synchronously BEFORE another account becomes active: empty what belongs to the one that is leaving. */
export const onLeave = (fn: () => void): (() => void) => { leavers.add(fn); return () => { leavers.delete(fn); }; };
/** Nobody was active and now this account is: the app has just started, or someone signed in. */
export const onEnter = (fn: (id: string) => void): (() => void) => { enterers.add(fn); return () => { enterers.delete(fn); }; };
/** Every change of the active account goes through here; `apply` sets activeId. The same account again (a renewed token) leaves nothing. */
export function moveTo(id: string | null, apply: () => void): void {
  if (id !== account) {
    const was = account; n++; account = id;
    if (was === null) { for (const fn of [...enterers]) try { fn(id as string); } catch { /* as below */ } }   // nobody is leaving: at start this would throw away what was saved for this very account
    else for (const fn of [...leavers]) try { fn(); } catch { /* one store must not keep another's data alive */ } }
  apply();
}
/** Set while the cleanups of a removed screen run (lib/screenScope): the scope it was opened in. */
export const closing: { by: Scope | null } = { by: null };
/** What is being sent right now comes from a screen of an account that is gone. */
export const outOfScope = (): boolean => closing.by !== null && !same(closing.by);
