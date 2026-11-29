/** Which account this phone gets push messages for. Pure, the phone and the server are injected (test/pushOwner.test.ts).
 *  The server sends to the account the phone's push token was registered for. Without this, after a switch or a sign-out the phone went on
 *  showing the old account's messages: up to six hours, or for ever when nobody else signed in. */
export type Rec = { token: string; account: string };
export const RELEASE_MS = 3_000, QUIET_MS = 6 * 3600_000;
export function pushOwner(d: { load(): Promise<Rec | null>; save(r: Rec | null): Promise<void>; account(): string | null; now(): number;
  /** asks the phone and registers; gives the token, or null when that wasn't possible */ register(): Promise<string | null>; remove(token: string): Promise<unknown>; wait(ms: number): Promise<unknown> }) {
  let ok: { account: string; at: number } | null = null; let busy: Promise<void> | null = null;
  return {
    /** Before the account changes or signs out, still with its own session: stop sending its messages here. Never holds the person up for long. */
    async release(): Promise<void> {
      ok = null; const r = await d.load().catch(() => null); if (!r || r.account !== d.account()) return;
      const done = await Promise.race([d.remove(r.token).then(() => true, () => false), d.wait(RELEASE_MS).then(() => false)]);
      if (done) await d.save(null).catch(() => {});
    },
    /** The token to tell the server when this account signs out, so it is dropped in the same step. */
    async tokenOf(account: string | null): Promise<string | null> { const r = await d.load().catch(() => null); return r && r.account === account ? r.token : null; },
    /** Registers the active account: at once when it isn't the one registered, else at most every six hours. */
    ensure(): Promise<void> {
      const a = d.account(); if (!a || (ok && ok.account === a && d.now() - ok.at < QUIET_MS)) return Promise.resolve();
      return (busy ??= (async () => {
        for (let i = 0; i < 3; i++) {
          const who = d.account(); if (!who) return; const token = await d.register().catch(() => null);
          if (!token || d.account() !== who) { if (d.account() && d.account() !== who) continue; return; }   // switched meanwhile: once more, for the new one
          await d.save({ token, account: who }).catch(() => {}); ok = { account: who, at: d.now() }; return;
        }
      })().finally(() => { busy = null; }));
    },
    registered: () => ok,
  };
}
