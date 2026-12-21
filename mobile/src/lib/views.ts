// Pulse Signals client: post views + watch time for ranking and creator analytics.
// A post is "seen" while it's on screen; time on screen accumulates and is sent in batches (POST /me/views, ≤50 items)
// every ~10 s, when the app goes to the background, or when a screen asks for a flush. If the server answers 403
// (admin switched features.watchEvents off) or 404 (older server), sending stops for this app session.
import { AppState } from 'react-native';
import { call, online } from './api';
import { onLeave } from './accountScope';
import { boostEnd, boostStart } from './boostSeen';

export type ViewSource = 'feed' | 'flicks' | 'profile' | 'search' | 'share' | 'other';
type Item = { postId: string; watchMs: number; completed: boolean; source: ViewSource };

const open = new Map<string, { since: number; source: ViewSource }>();  // posts on screen right now
const pending = new Map<string, Item>();                                 // accumulated, not yet sent
let disabled = false; let timer: ReturnType<typeof setInterval> | null = null; let sending = false;

const key = (id: string, s: ViewSource) => `${id}|${s}`;
// owner 21 Dec ideas: skip what I've seen (seenSkip OFF). Posts looked at for 1.5 s in the feed are kept on this phone (last 2,000);
// the feed hides those seen before this app start, so nothing vanishes while scrolling. Cleared at sign-out.
const SEEN_KEY = 'vl.seenFeed'; let seenFeed: string[] = []; let seenAtStart = new Set<string>();
const AS = () => require('@react-native-async-storage/async-storage').default;
try { AS().getItem(SEEN_KEY).then((v: string | null) => { try { seenFeed = JSON.parse(v || '[]'); seenAtStart = new Set(seenFeed); } catch {} }).catch(() => {}); } catch {}
onLeave(() => { seenFeed = []; seenAtStart = new Set(); try { AS().removeItem(SEEN_KEY).catch(() => {}); } catch {} });
function keepSeen(id: string) { if (seenFeed.includes(id)) return; seenFeed.push(id); if (seenFeed.length > 2000) seenFeed = seenFeed.slice(-2000); try { AS().setItem(SEEN_KEY, JSON.stringify(seenFeed)).catch(() => {}); } catch {} }
export const seenBefore = (id: string) => seenAtStart.has(id);
const PREF = 'vl.seenSkip'; let skipOn = false; const skipSubs = new Set<() => void>();
try { AS().getItem(PREF).then((v: string | null) => { skipOn = v === '1'; skipSubs.forEach(f => f()); }).catch(() => {}); } catch {}
export function setSeenSkip(on: boolean) { skipOn = on; try { AS().setItem(PREF, on ? '1' : '0').catch(() => {}); } catch {} skipSubs.forEach(f => f()); }
export function useSeenSkip(): boolean { const R = require('react'); const [, t] = R.useState(0); R.useEffect(() => { const f = () => t((x: number) => x + 1); skipSubs.add(f); return () => { skipSubs.delete(f); }; }, []); return skipOn; }
function add(postId: string, source: ViewSource, ms: number, completed = false) {
  if (source === 'feed' && ms >= 1500) keepSeen(postId);
  const k = key(postId, source); const cur = pending.get(k) ?? { postId, watchMs: 0, completed: false, source };
  cur.watchMs = Math.min(3_600_000, cur.watchMs + Math.max(0, Math.round(ms))); cur.completed = cur.completed || completed; pending.set(k, cur);
}

/** Call when a post becomes visible. Safe to call repeatedly. `list` = the list it is shown in, when that isn't `source` (boostRules.ts). */
export function viewStart(postId: string, source: ViewSource, list: string = source) {
  boostStart(postId, list);
  if (disabled || !online()) return;
  if (!open.has(postId)) open.set(postId, { since: Date.now(), source });
  ensureTimer();
}
/** Call when a post leaves the screen (completed = a video played to the end). */
export function viewEnd(postId: string, completed = false) { boostEnd(postId); close(postId, completed); }
function close(postId: string, completed = false) {
  const o = open.get(postId); if (!o) { if (completed) add(postId, 'other', 0, true); return; }
  open.delete(postId); add(postId, o.source, Date.now() - o.since, completed);
}
/** Mark a video as watched to the end without closing its timer. */
export function viewCompleted(postId: string) { const o = open.get(postId); add(postId, o?.source ?? 'other', 0, true); }

/** Roll open timers into pending and send one batch. */
export async function flushViews() {
  if (disabled || sending || !online()) return;
  const now = Date.now();
  for (const [id, o] of open) { add(id, o.source, now - o.since); o.since = now; }
  const items = [...pending.values()].filter(i => i.watchMs > 0 || i.completed).slice(0, 50);
  if (!items.length) return;
  sending = true;
  try {
    await call('POST', '/me/views', { items });
    for (const i of items) pending.delete(key(i.postId, i.source));
  } catch (e: any) {
    if (e?.status === 403 || e?.status === 404) { disabled = true; pending.clear(); open.clear(); stopTimer(); }
    // network errors: keep the batch and retry on the next tick
  } finally { sending = false; }
}

function ensureTimer() { if (!timer) timer = setInterval(() => { flushViews(); if (!open.size && !pending.size) stopTimer(); }, 10_000); }
function stopTimer() { if (timer) { clearInterval(timer); timer = null; } }
AppState.addEventListener('change', s => { if (s !== 'active') { for (const id of [...open.keys()]) close(id); flushViews(); } });

/** Test/debug helper. */
export const _viewsState = () => ({ open: open.size, pending: [...pending.values()], disabled });
onLeave(() => { pending.clear(); open.clear(); disabled = false; });   // what one account watched is never sent as another's
