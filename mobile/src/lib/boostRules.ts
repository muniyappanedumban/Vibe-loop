// Boosted posts and Blinks: what the app tells the server it really showed (POST /boosts/seen, vibeloop2). Money rides on it, so:
// on screen for a full second with the app open and the same page in front; told once per token; never for another account. Pure, see boostSeen.ts.
export type Boosted = { id: string; boostToken?: string; boostSeen?: string };
export type SeenEvent = { eventId: string; boostId: string; kind: string; at: number };
export const SEEN_MS = 1000, BATCH = 20, TOO_OLD = 6 * 3_600_000, RETRY_MS = 10_000, SOON_MS = 2000;
type Deps = { now: () => number; later: (f: () => void, ms: number) => unknown; cancel: (t: any) => void; newId: () => string;
  /** the page in front, or null when the app is in the background */ front: () => string | null; send: (events: SeenEvent[]) => Promise<unknown> };
export function makeBoostSeen(d: Deps) {
  let tokens = new Map<string, { token: string; kind: string }>(); let told = new Set<string>(); let waiting: SeenEvent[] = []; let turn = 0;
  const open = new Map<string, unknown>(); let timer: unknown = null; let sending = false;
  const plan = (ms: number) => { if (timer == null && waiting.length) timer = d.later(() => { timer = null; void flush(); }, ms); };
  const flush = async () => {
    if (sending) return; waiting = waiting.filter(e => d.now() - e.at < TOO_OLD); const batch = waiting.slice(0, BATCH); if (!batch.length) return;
    sending = true; const mine = turn; let again = false;
    try { await d.send(batch); } catch (e: any) { const s = e?.status; again = !s || s === 429 || s >= 500; }   // refused (boosts are off, too late): dropped
    if (mine !== turn) return;   // another account now: leave() has already emptied everything
    sending = false; if (!again) waiting = waiting.filter(e => !batch.includes(e));
    plan(again ? RETRY_MS : SOON_MS);
  };
  return {
    /** Lists from the server: the app's own copies of posts don't keep the token. */
    remember(items: Boosted[] | undefined) { for (const p of items ?? []) if (p?.boostToken && p.boostSeen) { tokens.delete(p.id); tokens.set(p.id, { token: p.boostToken, kind: p.boostSeen }); } while (tokens.size > 300) tokens.delete(tokens.keys().next().value!); },
    start(id: string) {
      const t = tokens.get(id); const page = d.front(); if (!t || told.has(t.token) || open.has(id) || page == null) return;
      open.set(id, d.later(() => { open.delete(id); if (d.front() !== page || told.has(t.token)) return;
        told.add(t.token); waiting.push({ eventId: d.newId(), boostId: t.token, kind: t.kind, at: d.now() }); plan(SOON_MS); }, SEEN_MS));
    },
    end(id: string) { const t = open.get(id); if (t !== undefined) { d.cancel(t); open.delete(id); } },
    leave() { turn++; for (const t of open.values()) d.cancel(t); if (timer != null) d.cancel(timer); open.clear(); timer = null; sending = false; tokens = new Map(); told = new Set(); waiting = []; },
    flush, waiting: () => waiting,
  };
}
