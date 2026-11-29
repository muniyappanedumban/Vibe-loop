/** Which account this phone gets push messages for. Pure, the phone and the server are injected (test/pushOwner.test.ts).
 *  The server sends to the account the phone's push token was registered for. Without this, after a switch or a sign-out the phone went on
 *  showing the old account's messages: up to six hours, or for ever when nobody else signed in. */
export type Rec = { token: string; account: string };
export const RELEASE_MS = 3_000, QUIET_MS = 6 * 3600_000;
export function pushOwner(d: { load(): Promise<Rec | null>; save(r: Rec | null): Promise<void>; account(): string | null; now(): number;
  /** asks the phone and registers; gives the token, or null when that wasn't possible */ register(ask: boolean): Promise<string | null>; remove(token: string): Promise<unknown>; wait(ms: number): Promise<unknown> }) {
  let ok: { account: string; at: number } | null = null; let busy: Promise<void> | null = null; let inflight: Promise<unknown> | null = null; let leaving: string | null = null;
  return {
    /** Before the account changes or signs out, still with its own session: stop sending its messages here. Never holds the person up for long. */
    async release(): Promise<void> {
      ok = null; const r = await d.load().catch(() => null); if (!r || r.account !== d.account()) return;
      const done = await Promise.race([d.remove(r.token).then(() => true, () => false), d.wait(RELEASE_MS).then(() => false)]);
      if (done) await d.save(null).catch(() => {});
    },
    /** Every registration goes through here. The token is remembered BEFORE the server hears of it, so a sign-out always knows what to drop. */
    async registering(token: string, account: string, post: () => Promise<unknown>): Promise<void> {
      await d.save({ token, account });
      if (d.account() !== account || leaving === account) throw new Error('signing out');
      const p = post(); inflight = p; try { await p; } finally { if (inflight === p) inflight = null; }
    },
    /** This account signs out, and until left() nothing registers for it. Gives the phone's token, so the server drops it in the same step: whoever it was
     *  remembered for, the server only drops this account's own. A registration on its way is waited for, not for long. */
    async leave(account: string | null): Promise<string | null> {
      leaving = account; ok = null; if (inflight) await Promise.race([inflight.catch(() => {}), d.wait(RELEASE_MS)]);
      return (await d.load().catch(() => null))?.token ?? null;
    },
    left(): void { leaving = null; },
    /** Registers the active account: at once when it isn't the one registered, else at most every six hours. */
    ensure(ask = true): Promise<void> {
      const a = d.account(); if (!a || a === leaving || (ok && ok.account === a && d.now() - ok.at < QUIET_MS)) return Promise.resolve();
      return (busy ??= (async () => {
        for (let i = 0; i < 3; i++) {
          const who = d.account(); if (!who) return; const token = await d.register(ask).catch(() => null);
          if (!token || d.account() !== who) { if (d.account() && d.account() !== who) continue; return; }   // switched meanwhile: once more, for the new one
          await d.save({ token, account: who }).catch(() => {}); ok = { account: who, at: d.now() }; return;
        }
      })().finally(() => { busy = null; }));
    },
    registered: () => ok,
  };
}
