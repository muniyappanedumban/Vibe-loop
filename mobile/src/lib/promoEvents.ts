// Batched, idempotent promotion events (POST /promos/events, Promotion Centre §16/§17). Each event has its own uuid, so
// a retried batch is counted once. Missing endpoint (older server) → events are dropped quietly.
import { call, online } from './api';
import { scope } from './accountScope';
import { deviceId } from './device';

export type PromoEvent = 'serve' | 'render' | 'view2s' | 'w5' | 'click' | 'skip' | 'complete' | 'close' | 'hide' | 'report' | 'dismiss';
const MAX = 200;   // each event stays its viewer's: sent only while that account is active
let q: { who: string | null; ev: any }[] = []; let timer: any = null; let dead = false;
const uuid = () => 'ev_' + Date.now().toString(36) + Math.random().toString(36).slice(2, 10);
export async function track(promoId: string, version: number | undefined, type: PromoEvent, extra: Record<string, any> = {}) {
  if (dead) return;
  const who = scope().account, at = Date.now(), dev = await deviceId();
  q.push({ who, ev: { eventId: uuid(), promoId, version: version ?? 1, type, at, deviceId: dev, ...extra } }); if (q.length > MAX) q.shift();
  if (q.filter(x => x.who === who).length >= 20) flush(); else if (!timer) timer = setTimeout(flush, 8000);
}
export async function flush() {
  clearTimeout(timer); timer = null; if (!q.length || !online()) return;
  const who = scope().account; const batch = q.filter(x => x.who === who).slice(0, 50); if (!batch.length) return; q = q.filter(x => !batch.includes(x));
  try { await call('POST', '/promos/events', { events: batch.map(x => x.ev) }); }
  catch (e: any) { if (e?.status === 404) { dead = true; return; } if (!e?.status || e.status >= 500) q.unshift(...batch); }  // retry later; same eventIds
}
