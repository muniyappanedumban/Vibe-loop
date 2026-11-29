// Chat history paging, pure so it can be tested (test/msgPages.test.ts). A page from GET /conv/{id}/messages is the truth for its
// whole range: rows we hold inside that range and not in the page were deleted or expired, so they go. `full` = the page came back
// with fewer rows than asked, so nothing older exists.
export type Row = { id: string; at: number; expiresAt?: number | null; plain?: string; enc?: any };
export const PAGE = 100;
const alive = <T extends Row>(xs: T[], now: number) => xs.filter(m => !m.expiresAt || m.expiresAt > now);

/** Put `page` into `list`. `upTo` = exclusive upper end of the page's range (null = newest page). */
export function mergePage<T extends Row>(list: T[], page: T[], upTo: { id: string; at: number } | null, full: boolean, now = Date.now()): T[] {
  const ids = new Set(page.map(m => m.id)); const old = new Map(list.map(m => [m.id, m]));
  // keep what this device already decrypted, but only for the very same ciphertext
  const fresh = page.map(m => { const o = old.get(m.id); return o?.plain !== undefined && JSON.stringify(o.enc) === JSON.stringify(m.enc) ? { ...m, plain: o.plain } : m; });
  const cut = upTo ? list.findIndex(m => m.id === upTo.id) : list.length;
  if (upTo && cut < 0) return alive(list, now);               // the list was reset while this page was loading: don't create a gap
  const above = list.slice(cut).filter(m => !ids.has(m.id));
  const first = page[0];
  let below = full || !first ? [] : list.slice(0, cut).filter(m => !ids.has(m.id) && m.at <= first.at);
  // newest page: rows below it only stay if the old list reached it, otherwise messages in between were never loaded
  if (!upTo && below.length && !list.some(m => ids.has(m.id))) below = [];
  return alive([...below, ...fresh, ...above], now);
}
/** Replace one message in place (a live edit, reaction or delete of a message outside the newest page). */
export function putMsg<T extends Row>(list: T[], m: T): T[] {
  return list.map(x => (x.id !== m.id ? x : x.plain !== undefined && JSON.stringify(x.enc) === JSON.stringify(m.enc) ? { ...m, plain: x.plain } : m));
}
