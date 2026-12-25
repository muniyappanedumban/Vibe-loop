// Chat history paging, pure so it can be tested (test/msgPages.test.ts). A page from GET /conv/{id}/messages is the truth for its
// whole range: rows we hold inside that range and not in the page were deleted or expired, so they go. `full` = the page came back
// with fewer rows than asked, so nothing older exists.
import { keepSame } from './keepSame';
export type Row = { id: string; at: number; expiresAt?: number | null; plain?: string; enc?: any };
export const PAGE = 100;
const alive = <T extends Row>(xs: T[], now: number) => xs.filter(m => !m.expiresAt || m.expiresAt > now);
/** What only this phone knows about a sealed message: its words, its photos, and what is to be said about the key. */
const MINE = ['plain', 'media', 'unverified', 'keyState'];
/** One message as the server says it now, with what this phone opened in it, but only for the very same ciphertext. The same object when nothing changed, so its bubble is not drawn again. */
const now1 = <T extends Row>(o: T | undefined, m: T): T => (!o ? m : keepSame(o, o.plain !== undefined && JSON.stringify(o.enc) === JSON.stringify(m.enc) ? { ...m, ...Object.fromEntries(MINE.filter(k => (o as any)[k] !== undefined).map(k => [k, (o as any)[k]])) } : m));

/** The list we had, when these are the very same rows. */
const sameRows = <T,>(was: T[], now: T[]): T[] => (was.length === now.length && now.every((m, i) => m === was[i]) ? was : now);

/** Put `page` into `list`. `upTo` = exclusive upper end of the page's range (null = newest page). */
export function mergePage<T extends Row>(list: T[], page: T[], upTo: { id: string; at: number } | null, full: boolean, now = Date.now()): T[] {
  const ids = new Set(page.map(m => m.id)); const old = new Map(list.map(m => [m.id, m]));
  const fresh = page.map(m => now1(old.get(m.id), m));
  const cut = upTo ? list.findIndex(m => m.id === upTo.id) : list.length;
  if (upTo && cut < 0) return alive(list, now);               // the list was reset while this page was loading: don't create a gap
  const above = list.slice(cut).filter(m => !ids.has(m.id));
  const first = page[0];
  let below = full || !first ? [] : list.slice(0, cut).filter(m => !ids.has(m.id) && m.at <= first.at);
  // newest page: rows below it only stay if the old list reached it, otherwise messages in between were never loaded
  if (!upTo && below.length && !list.some(m => ids.has(m.id))) below = [];
  return sameRows(list, alive([...below, ...fresh, ...above], now));
}
/** Replace one message in place (a live edit, reaction or delete of a message outside the newest page). */
export function putMsg<T extends Row>(list: T[], m: T): T[] {
  return sameRows(list, list.map(x => (x.id !== m.id ? x : now1(x, m))));
}
