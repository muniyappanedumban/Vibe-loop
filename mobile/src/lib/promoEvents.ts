// Batched, idempotent promotion events (POST /promos/events, Promotion Centre §16/§17). Each event has its own uuid, so
// a retried batch is counted once. Missing endpoint (older server) → events are dropped quietly.
import { call, online } from './api';
import { deviceId } from './device';

export type PromoEvent = 'serve' | 'render' | 'view2s' | 'w5' | 'click' | 'visit' | 'swipe' | 'skip' | 'complete' | 'close' | 'hide' | 'report' | 'dismiss';
let q: any[] = []; let timer: any = null; let dead = false;
const uuid = () => 'ev_' + Date.now().toString(36) + Math.random().toString(36).slice(2, 10);
export async function track(promoId: string, version: number | undefined, type: PromoEvent, extra: Record<string, any> = {}) {
  if (dead) return;
  q.push({ eventId: uuid(), promoId, version: version ?? 1, type, at: Date.now(), deviceId: await deviceId(), ...extra });
  if (q.length >= 20) flush(); else if (!timer) timer = setTimeout(flush, 8000);
}
export async function flush() {
  clearTimeout(timer); timer = null; if (!q.length || !online()) return;
  const batch = q.splice(0, 50);
  try { await call('POST', '/promos/events', { events: batch }); }
  catch (e: any) { if (e?.status === 404) { dead = true; return; } if (!e?.status || e.status >= 500) q.unshift(...batch); }  // retry later; same eventIds
}
