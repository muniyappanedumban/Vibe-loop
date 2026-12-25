// Boosted posts and Blinks: what the app tells the server it really showed (POST /boosts/seen, vibeloop2). Money rides on it, so:
// - one uninterrupted second on screen, with the app open, nothing over it and the same page in front (vibeloop5: leaving stops the second, coming back starts a new one);
// - a token counts only in the list that brought it: the same post seen in another list, a profile or a shared link is an ordinary view;
// - told once per token; never for another account. Pure, see boostSeen.ts.
import { num } from './locale';
export type Boosted = { id: string; boostToken?: string; boostSeen?: string };
export type SeenEvent = { eventId: string; boostId: string; kind: string; at: number };
export const SEEN_MS = 1000, BATCH = 20, TOO_OLD = 6 * 3_600_000, RETRY_MS = 10_000, SOON_MS = 2000, LATE_MS = 500;
type Deps = { now: () => number; later: (f: () => void, ms: number) => unknown; cancel: (t: any) => void; newId: () => string;
  page: () => string; /** the app is open and nothing covers the page */ clear: () => boolean; send: (events: SeenEvent[]) => Promise<unknown> };
type Tok = { token: string; kind: string };
type On = { from: string; page: string; since: number; timer: unknown };
export function makeBoostSeen(d: Deps) {
  let lists = new Map<string, Map<string, Tok | null>>(); let told = new Set<string>(); let waiting: SeenEvent[] = []; let turn = 0;
  const on = new Map<string, On>(); let timer: unknown = null; let sending = false;
  const plan = (ms: number) => { if (timer == null && waiting.length) timer = d.later(() => { timer = null; void flush(); }, ms); };
  const flush = async () => {
    if (sending) return; waiting = waiting.filter(e => d.now() - e.at < TOO_OLD); const batch = waiting.slice(0, BATCH); if (!batch.length) return;
    sending = true; const mine = turn; let again = false;
    try { await d.send(batch); } catch (e: any) { const s = e?.status; again = !s || s === 429 || s >= 500; }   // refused (boosts are off, too late): dropped
    if (mine !== turn) return;   // another account now: leave() has already emptied everything
    sending = false; if (!again) waiting = waiting.filter(e => !batch.includes(e));
    plan(again ? RETRY_MS : SOON_MS);
  };
  const seeing = (o: On) => d.clear() && d.page() === o.page;
  const stop = (o: On) => { if (o.timer != null) d.cancel(o.timer); o.timer = null; };
  const arm = (id: string, o: On) => {
    const t = lists.get(o.from)?.get(id); if (o.timer != null || !t || told.has(t.token) || !seeing(o)) return;
    o.since = d.now();
    o.timer = d.later(() => {
      o.timer = null; if (on.get(id) !== o || !seeing(o)) return;
      if (d.now() - o.since > SEEN_MS + LATE_MS) return arm(id, o);   // the phone held the timer back: that second wasn't watched
      if (lists.get(o.from)?.get(id)?.token !== t.token || told.has(t.token)) return;
      told.add(t.token); waiting.push({ eventId: d.newId(), boostId: t.token, kind: t.kind, at: d.now() }); plan(SOON_MS);
    }, SEEN_MS);
  };
  return {
    /** A page of a list, as it came from the server (the app's own copies of posts don't keep the token). first = the list starts anew.
     *  On later pages the first answer about a post stays, as the list keeps the card it already shows. */
    remember(from: string, items: Boosted[] | undefined, first: boolean) {
      const m = (!first && lists.get(from)) || new Map<string, Tok | null>(); lists.set(from, m);
      for (const p of items ?? []) if (p?.id && !m.has(p.id)) m.set(p.id, p.boostToken && p.boostSeen ? { token: p.boostToken, kind: p.boostSeen } : null);
    },
    /** The list is empty or replaced by the phone's own copy: nothing in it is the boosted place any more. */
    drop(from: string) { const m = lists.get(from); if (m) for (const id of m.keys()) m.set(id, null); },
    /** The list is gone for good (its page closed). */
    forget(from: string) { lists.delete(from); },
    start(id: string, from: string) { const was = on.get(id); if (was) { if (was.from === from && was.page === d.page()) return; stop(was); } const o: On = { from, page: d.page(), since: 0, timer: null }; on.set(id, o); arm(id, o); },
    end(id: string) { const o = on.get(id); if (o) { stop(o); on.delete(id); } },
    /** The app's state, the page or what covers it changed. */
    check() { for (const [id, o] of on) if (seeing(o)) arm(id, o); else stop(o); },
    leave() { turn++; for (const o of on.values()) stop(o); if (timer != null) d.cancel(timer); on.clear(); timer = null; sending = false; lists = new Map(); told = new Set(); waiting = []; },
    flush, waiting: () => waiting,
  };
}

/** A boost's count of people. null: the server hides it because fewer than 50 people were reached; a missing one is still 0. */
export const boostCount = (n: number | null | undefined): string => (n === null ? 'fewer than 50' : String(n ?? 0));
/** Views and clicks are hidden with it, but 40 people can make 120 views: no number is claimed. Also for an advertiser's campaign. */
export const boostViews = (n: number | null | undefined): string => (n === null ? 'Hidden' : num(n ?? 0, 3));
/** An advertiser's campaign. Hidden numbers come as null (vibeloop2's ad_numbers.py), also for one that hasn't begun: nobody can have seen that yet, so it says 0.
 *  What was spent can't tell: a campaign paid by click has views before it has cost anything. */
export function campaignCounts(c: { impressions?: number | null; clicks?: number | null; reach?: number | null; startAt?: number; spent?: number }, now = Date.now()) {
  const v = (n: number | null | undefined) => (n === null && !c.spent && (c.startAt ?? 0) > now ? 0 : n);
  return { impressions: boostViews(v(c.impressions)), clicks: boostViews(v(c.clicks)), reach: boostCount(v(c.reach)) };
}
