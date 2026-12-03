/** Lists that show messages from many chats at once (Star Box, Find Anything, Saved). Pure (test/starBox.test.ts). */
type C = { id: string; locked: boolean }; type M = { id: string; convId: string; starred: boolean; deleted?: boolean; expiresAt?: number | null; at: number };
/** A locked chat (Vibe Lock) asks for the fingerprint or screen lock to open, so its messages are never listed outside it. The vault is asked separately (useShown). */
export const behindLock = (convs: readonly C[], lockOn: boolean, id: string): boolean => lockOn && convs.some(c => c.id === id && c.locked);
/** Starred messages that may be listed, newest first. */
export const starBox = <T extends M>(all: readonly T[], convs: readonly C[], shown: (id: string) => boolean, lockOn: boolean, now: number): T[] =>
  all.filter(m => m.starred && !m.deleted && !(m.expiresAt && m.expiresAt <= now) && convs.some(c => c.id === m.convId) && shown(m.convId) && !behindLock(convs, lockOn, m.convId)).sort((a, b) => b.at - a.at);
/** Hop Share (long-press on a post's chat button): the latest chat, or null when the person must choose, because Hush or that chat is locked. A hidden chat counts as not there. */
export const hopChat = <T extends C>(sorted: readonly T[], shown: (id: string) => boolean, lockOn: boolean, hushOpen: boolean): T | null => {
  const last = hushOpen ? sorted.find(c => shown(c.id)) : undefined; return last && !(lockOn && last.locked) ? last : null; };
