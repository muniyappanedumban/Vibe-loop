/** Who signed in on this phone since the app knows about it. Written by api.ts BEFORE the account gets a place in the session, so it is there whatever is killed,
 *  reloaded or lost afterwards. It is kept in the same storage as the session and never removed: a list of accounts says who is here, not since when. */
export const newcomerKey = (id: string) => `vibeloop.newcomer.${id.replace(/[^\w.-]/g, '_')}`;
type Plain = { getItem(k: string): Promise<string | null>; setItem(k: string, v: string): Promise<void> };
type Read = (k: string) => Promise<string | null>;
export const OLD = 'vibeloop.vault.v1', NOTE = 'vibeloop.vault.note', COPY = 'vibeloop.vault.note.copy';   // vaultStore's names (a test holds them equal)
/** A vault from before accounts were kept apart is the only thing the mark protects, and this version never makes one. "Known to be none": nothing is there, and nothing says that something was. */
const noOldVault = async (s: Plain, secure: Read): Promise<boolean> => {
  try {
    if (await secure(OLD) !== null) return false;
    for (const t of [await s.getItem(NOTE), await secure(COPY)]) if (t !== null) { const n = JSON.parse(t); if (!Array.isArray(n?.had) || n.had.includes(OLD) || n.unsure !== undefined) return false; }
    return true;
  } catch { return false; }
};
/** 'unmarked': it couldn't be stored, and there is nothing it would protect; the account may not stay signed in (the same storage keeps the session).
 *  Throws when it can't be stored and there is an old vault, or that can't be known: then the sign-in must not go on. secure: how the vault reads (a browser: localStorage). */
export const markNewcomer = async (s: Plain, secure: Read, id: string): Promise<'marked' | 'unmarked'> => {
  try { await s.setItem(newcomerKey(id), '1'); return 'marked'; } catch { /* below */ }
  if (await noOldVault(s, secure)) return 'unmarked';
  throw new Error('This phone’s storage is full or can’t be written, so you weren’t signed in. Free some space and try again.');
};
/** Those of them that carry the mark. A mark that can't be read throws: nobody is taken for someone who was here before. */
export const marked = async (s: Pick<Plain, 'getItem'>, ids: string[]): Promise<string[]> => { const out: string[] = []; for (const id of ids) if ((await s.getItem(newcomerKey(id))) !== null) out.push(id); return out; };
/** A sign-in that was refused after the server had agreed: that one session is ended with its own token, so it doesn't stay among the account's devices. Never waited for, never fails. */
export const endUnused = (apiUrl: string, token: string, ms = 5000): void => {
  const c = new AbortController(); const t = setTimeout(() => c.abort(), ms);
  Promise.resolve().then(() => fetch(apiUrl + '/auth/logout', { method: 'POST', signal: c.signal, headers: { 'content-type': 'application/json', authorization: `Bearer ${token}` } })).catch(() => {}).finally(() => clearTimeout(t));
};
