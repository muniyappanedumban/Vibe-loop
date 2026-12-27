// A sign-in made without a device id (an older app, a session made from outside the app) can't sign its keys: the server answers
// 409 "This device has no device id" and that never changes for that sign-in. It was asked again on every start (and failed in
// silence each time). Now it is asked once: the answer is remembered for the account until the next sign-in, which makes a new session.
export type Kept = { get: (k: string) => Promise<string | null>; set: (k: string, v: string) => Promise<unknown>; remove: (k: string) => Promise<unknown> };
const KEY = (account: string) => `vl.e2ee.nosign.${account}`;
/** Only this answer counts: any other refusal (the limit of devices, a server fault) is asked again. */
export const noDeviceId = (e: unknown): boolean => (e as any)?.status === 409 && /no device id/i.test(String((e as any)?.message ?? ''));
export const skipSign = async (kept: Kept, account: string): Promise<boolean> => { try { return (await kept.get(KEY(account))) === '1'; } catch { return false; } };
/** Returns whether it was noted. */
export const noteNoSign = async (kept: Kept, account: string, e: unknown): Promise<boolean> => { if (!noDeviceId(e)) return false; try { await kept.set(KEY(account), '1'); } catch {} return true; };
/** A new sign-in is a new session: asked again. */
export const signedInAgain = async (kept: Kept, account: string): Promise<void> => { try { await kept.remove(KEY(account)); } catch {} };
