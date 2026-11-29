/** How the vault hears about the session. The app and the tests (with the real session library) use this very function. */
export type Known = 'no' | 'yes' | 'failed';
type Session = { getState(): { activeId: string | null }; subscribe(f: (s: { activeId: string | null }, p: { activeId: string | null }) => void): () => void;
  persist: { hasHydrated(): boolean; onFinishHydration(f: () => void): () => void } };
export const WAIT_MS = 10_000;
/** known: 'yes' once the stored session was read; 'failed' when it wasn't within WAIT_MS (storage that fails says nothing at all). */
export function wireSession(session: Session, v: { load(): Promise<void>; sessionKnown(): Promise<void> }, later: (f: () => void, ms: number) => unknown = setTimeout): void {
  session.persist.onFinishHydration(() => { v.sessionKnown().catch(() => {}); });
  session.subscribe((s, p) => { if (s.activeId !== p.activeId) v.load().catch(() => {}); });
  later(() => { if (!session.persist.hasHydrated()) v.sessionKnown().catch(() => {}); }, WAIT_MS);
  (session.persist.hasHydrated() ? v.sessionKnown() : v.load()).catch(() => {});
}
/** For Deps.known: started = when the app began to wait, by a clock that only runs forward. */
export const sessionState = (session: Pick<Session, 'persist'>, clock: () => number, started: number): Known => (session.persist.hasHydrated() ? 'yes' : clock() - started >= WAIT_MS ? 'failed' : 'no');
