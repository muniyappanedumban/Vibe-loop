// Which chats were sealed, remembered on this phone per account. A server that says "not sealed" doesn't end it: only the person does.
// Gap: on a new phone, a chat whose encrypted messages are all older than the loaded page isn't noticed (sealGate.ts).
// Unreadable is "not known", never "no": wayOut refuses then.
export type Plain = { get(k: string): Promise<string | null>; set(k: string, v: string): Promise<unknown> };
const KEY = (account: string) => `vibeloop.sealed.${account.replace(/[^\w.-]/g, '_')}`;
const read = (v: string | null): string[] | null => { if (v === null) return []; try { const a = JSON.parse(v); return Array.isArray(a) && a.every(x => typeof x === 'string') ? a : null; } catch { return null; } };
let line: Promise<unknown> = Promise.resolve();
/** One after another: two chats sealed at once both stay. */
const turn = <T>(f: () => Promise<T>): Promise<T> => { const p = line.then(f, f); line = p.catch(() => {}); return p; };
export async function was(d: Plain, account: string | null, chat: string): Promise<boolean | 'unknown'> {
  if (!account || !chat) return 'unknown';
  try { const a = read(await d.get(KEY(account))); return a ? a.includes(chat) : 'unknown'; } catch { return 'unknown'; }
}
/** Kept, and read back. false: it isn't kept, so nothing may be said or sent as sealed. A damaged list isn't overwritten: it may hold others. */
export const remember = (d: Plain, account: string | null, chat: string): Promise<boolean> => turn(async () => {
  if (!account || !chat) return false;
  try { const a = read(await d.get(KEY(account))); if (!a) return false; if (!a.includes(chat)) await d.set(KEY(account), JSON.stringify([...a, chat])); return !!read(await d.get(KEY(account)))?.includes(chat); } catch { return false; }
});
/** Only after the person was asked and went on. */
export const forget = (d: Plain, account: string | null, chat: string): Promise<boolean> => turn(async () => {
  if (!account || !chat) return false;
  try { const a = read(await d.get(KEY(account))); if (!a) return false; await d.set(KEY(account), JSON.stringify(a.filter(x => x !== chat))); const b = read(await d.get(KEY(account))); return !!b && !b.includes(chat); } catch { return false; }
});
/** The account leaves this phone for good, or is erased. A plain sign-out keeps it: it only makes the app stricter. */
export const forgetAll = (d: Plain & { remove(k: string): Promise<unknown> }, account: string | null): Promise<boolean> => turn(async () => {
  if (!account) return false;
  try { await d.remove(KEY(account)); return (await d.get(KEY(account))) === null; } catch { return false; }
});
/** Anything in `enc`, also a form this app doesn't know yet: the stricter reading. */
const sealedMsg = (m: any): boolean => m?.enc !== null && m?.enc !== undefined;
/** What wayOut asks as `was`. The phone's own "yes" is enough. On a fresh phone a sealed message in the history counts as "was sealed"; a history that isn't loaded whole can't say "never".
 *  whole: every message of the chat the server has was loaded (null or unknown isn't). */
export function wasSealed(remembered: boolean | 'unknown', history: unknown, whole: unknown): boolean | 'unknown' {
  if (remembered === true) return true;
  if (Array.isArray(history) && history.some(sealedMsg)) return true;
  if (remembered !== false) return 'unknown';
  return Array.isArray(history) && whole === true ? false : 'unknown';
}
