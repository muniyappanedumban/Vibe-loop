/** bootstrapBundle (OFF): /bootstrap?with=… also returns the first-screen reads. Each answer is kept here once; the next
 * GET of exactly that path takes it (one use, within TTL) instead of going to the server. A miss, an old server or the
 * switch OFF means the normal fetch, so no screen changes behaviour. Cleared on account change. */
export const TTL_MS = 60_000;
let held = new Map<string, { v: any; at: number; acct: string }>();

export function bootPaths(dev: string, platform: string): string[] {
  const d = encodeURIComponent(dev);
  return ['/me/hush-settings', '/me/consents', '/me/wellbeing', '/status', '/pulse', '/moods/rings', '/motion/assets', '/follow/requests',
    '/addons/spark', '/me/creator/analytics?days=7', `/apps/family?platform=${platform}`,
    `/announcements/pending?trigger=launch&deviceId=${d}`, `/promos/slot?surface=launch&deviceId=${d}`];
}
export function withQuery(paths: string[]): string { return '/bootstrap?with=' + paths.map(encodeURIComponent).join(','); }
export function fill(bundle: any, acct: string, now = Date.now()) {
  held = new Map();
  if (bundle && typeof bundle === 'object' && !Array.isArray(bundle)) for (const [k, v] of Object.entries(bundle)) if (v !== null && v !== undefined) held.set(k, { v, at: now, acct });
}
export function take(path: string, acct: string, now = Date.now()): { hit: boolean; v?: any } {
  const e = held.get(path); if (!e) return { hit: false };
  held.delete(path);
  return e.acct === acct && now - e.at < TTL_MS ? { hit: true, v: e.v } : { hit: false };
}
export function clear() { held = new Map(); }
export const size = () => held.size;
