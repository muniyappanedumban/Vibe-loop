// The rules of lib/aiSwitch.ts without the network and React.
/** 'none': a server that doesn't have this switch yet; everything stays as it was before it. */
export type Ai = { state: 'loading' | 'unknown' | 'on' | 'off' | 'none'; say?: string };
/** `gone`: another account came in between; nothing further was asked, nothing is shown or said. */
export type Wrote = Ai & { failed?: string; gone?: boolean };
const UNREAD = 'Whether AI features are on couldn’t be read. Please try again.', NO = 'That did not work. Please try again.', LATER = 'AI features can’t be switched on here yet. Please update later.';
const GONE: Wrote = { state: 'unknown', gone: true };
/** Only a real boolean is an answer. */
export const aiOf = (r: any): Ai => (r?.on === true ? { state: 'on' } : r?.on === false ? { state: 'off' } : { state: 'unknown', say: UNREAD });
export type Call = (m: 'GET' | 'PUT', p: '/me/ai', b?: { on: boolean }) => Promise<any>;
export const readAi = (c: Call): Promise<Ai> => c('GET', '/me/ai').then(aiOf, e => (e?.status === 404 ? { state: 'none' as const } : { state: 'unknown' as const, say: e?.message || UNREAD }));
/** Asks for it, then shows what came back; a lost or odd answer is read again before anything is shown. An older server has no such route: off still works there the old way, on doesn't.
 *  mine: still the account, and the same visit to it, that this began with. Asked before EVERY further request and after every answer: a second request would go out as the other account. */
export async function writeAi(c: Call, on: boolean, oldOff: () => Promise<any>, mine: () => boolean): Promise<Wrote> {
  if (!mine()) return GONE;
  let why: string | undefined;
  try { const a = aiOf(await c('PUT', '/me/ai', { on })); if (!mine()) return GONE; if (a.state === 'on' || a.state === 'off') return a; }
  catch (e: any) {
    if (!mine()) return GONE;
    if (e?.status === 404 || e?.status === 405) {
      if (on) return { state: 'unknown', failed: LATER };
      try { await oldOff(); return mine() ? { state: 'off' } : GONE; } catch (x: any) { return mine() ? { state: 'unknown', failed: x?.message || NO } : GONE; }
    }
    why = e?.message;
  }
  const now = await readAi(c); if (!mine()) return GONE;
  return { ...now, failed: now.state === (on ? 'on' : 'off') ? undefined : why || NO };
}
/** Which visit to which account it is now: A, then B, then A again is another visit. */
export function visits(active: () => string | null, subscribe: (f: () => void) => void): () => () => boolean {
  let id = active(), n = 0; subscribe(() => { const now = active(); if (now !== id) { id = now; n++; } });
  return () => { const at = n, who = active(); return () => who !== null && n === at && active() === who; };
}
