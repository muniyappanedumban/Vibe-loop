/** Who signed in on this phone since the app knows about it. Written by api.ts BEFORE the account gets a place in the session, so it is there whatever is killed,
 *  reloaded or lost afterwards. It is kept in the same storage as the session and never removed: a list of accounts says who is here, not since when. */
export const newcomerKey = (id: string) => `vibeloop.newcomer.${id.replace(/[^\w.-]/g, '_')}`;
type Plain = { getItem(k: string): Promise<string | null>; setItem(k: string, v: string): Promise<void> };
type Read = (k: string) => Promise<string | null>;
/** Throws when it can't be stored: then the sign-in must not go on, whatever else is known about the phone. An exception for "there is no old vault here" was tried and taken out:
 *  a full phone may never have written the vault's note, and then one empty answer of secure storage looks the same (test/real/vaultNewcomer.mjs, blink). */
export const markNewcomer = async (s: Plain, _secure: Read, id: string): Promise<'marked' | 'unmarked'> => {
  try { await s.setItem(newcomerKey(id), '1'); return 'marked'; } catch { /* below */ }
  throw new Error('This phone’s storage is full or can’t be written, so you weren’t signed in. Free some space and try again.');
};
/** Those of them that carry the mark. A mark that can't be read throws: nobody is taken for someone who was here before. */
export const marked = async (s: Pick<Plain, 'getItem'>, ids: string[]): Promise<string[]> => { const out: string[] = []; for (const id of ids) if ((await s.getItem(newcomerKey(id))) !== null) out.push(id); return out; };
/** A sign-in that was refused after the server had agreed: that one session is ended with its own token, so it doesn't stay among the account's devices. Never waited for, never fails. */
export const endUnused = (apiUrl: string, token: string, ms = 5000): void => {
  const c = new AbortController(); const t = setTimeout(() => c.abort(), ms);
  Promise.resolve().then(() => fetch(apiUrl + '/auth/logout', { method: 'POST', signal: c.signal, headers: { 'content-type': 'application/json', authorization: `Bearer ${token}` } })).catch(() => {}).finally(() => clearTimeout(t));
};
