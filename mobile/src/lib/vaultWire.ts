/** How the vault hears about the session. The app and the tests (with the real session library) use this very function. */
export type Known = 'no' | 'yes' | 'failed';
type St = { activeId: string | null; token: string | null; accounts: { id: string }[] };
type Session = { getState(): St; subscribe(f: (s: St, p: St) => void): () => void;
  persist: { hasHydrated(): boolean; onFinishHydration(f: () => void): () => void } };
export const WAIT_MS = 10_000;
/** known: 'yes' once the stored session was read; 'failed' when it wasn't within WAIT_MS (storage that fails says nothing at all). */
let came = new Set<string>(), stored: string[] | null = null;
/** For Deps.signedIn. */
export const storedAccounts = (): string[] => stored ?? [];
export function wireSession(session: Session, v: { load(): Promise<void>; sessionKnown(): Promise<void> }, later: (f: () => void, ms: number) => unknown = setTimeout): void {
  came = new Set(); stored = null;
  // A token before the stored session was read means: this person signed in just now. They aren't one of the stored accounts, whatever the merge makes of the list.
  const now = () => { const s = session.getState(); if (!session.persist.hasHydrated() && s.token && s.activeId) came.add(s.activeId); };
  const take = () => { stored ??= session.getState().accounts.map(a => a.id).filter(id => !came.has(id)); };
  now(); if (session.persist.hasHydrated()) take(); session.subscribe(now);
  session.persist.onFinishHydration(() => { take(); v.sessionKnown().catch(() => {}); });
  session.subscribe((s, p) => { if (s.activeId !== p.activeId) v.load().catch(() => {}); });
  later(() => { if (!session.persist.hasHydrated()) v.sessionKnown().catch(() => {}); }, WAIT_MS);
  (session.persist.hasHydrated() ? v.sessionKnown() : v.load()).catch(() => {});
}
/** For Deps.known: started = when the app began to wait, by a clock that only runs forward. */
export const sessionState = (session: Pick<Session, 'persist'>, clock: () => number, started: number): Known => (session.persist.hasHydrated() ? 'yes' : clock() - started >= WAIT_MS ? 'failed' : 'no');
