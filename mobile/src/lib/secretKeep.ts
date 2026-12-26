// Secret chat (backend/app/secret_chat.py): once the other phone has a text, our server lets it go. What the server no longer sends stays here, on this phone,
// marked `onPhone`. Photos and voice notes stay on the server as in every chat: a phone's picture store is emptied by the phone. Pure, tested in test/secretKeep.test.ts.
export type Held = { id: string; at: number; from?: string; kind?: string; deleted?: boolean; pending?: boolean; expiresAt?: number | null; status?: string | null; attachment?: unknown; media?: unknown[]; ref?: unknown; onPhone?: boolean };
const words = (m: Held) => m.kind === 'text' && !m.attachment && !m.media?.length && !m.ref && !m.deleted && !m.pending;
/** The list after a load. `since`: when the chat became secret, null when it isn't. What was kept before stays also when the secret chat is over. */
export function keepHere<T extends Held>(was: T[], now: T[], since: number | null, t = Date.now()): T[] {
  if (since === null && !was.some(m => m.onPhone)) return now;
  const ids = new Set(now.map(m => m.id)); const mine = was.filter(m => !ids.has(m.id) && (m.onPhone || (since !== null && m.at >= since && words(m))) && !(m.expiresAt && m.expiresAt <= t));
  if (!mine.length) return now;
  const all = [...mine.map(m => (m.onPhone ? m : { ...m, onPhone: true, ...(m.status === 'sent' ? { status: 'delivered' } : {}) })), ...now].sort((a, b) => a.at - b.at || (a.id < b.id ? -1 : 1));      // the other phone took it, so it was delivered
  return all.length === was.length && all.every((m, i) => m === was[i]) ? was : all;
}
/** What this phone may tell the server it has: texts of the other person, written down here. The saved copy holds the newest 200. */
export const toTell = <T extends Held>(rows: T[], since: number): string[] => rows.slice(-200).filter(m => m.from !== 'me' && !m.onPhone && m.at >= since && words(m)).map(m => m.id);
