/** bootstrapBundle (OFF): /bootstrap?with=… also returns the first-screen reads. Each answer is kept here once; the next
 * GET of exactly that path takes it (one use, within TTL) instead of going to the server. A miss, an old server or the
 * switch OFF means the normal fetch, so no screen changes behaviour. Cleared on account change. */
export const TTL_MS = 60_000;
let held = new Map<string, { v: any; at: number; acct: string; early?: boolean }>();

export function bootPaths(dev: string, platform: string): string[] {
  const d = encodeURIComponent(dev);
  return ['/me/hush-settings', '/me/consents', '/me/wellbeing', '/status', '/pulse', '/moods/rings', '/motion/assets', '/follow/requests',
    '/addons/spark', '/me/creator/analytics?days=7', `/apps/family?platform=${platform}`,
    `/announcements/pending?trigger=launch&deviceId=${d}`, `/promos/slot?surface=launch&platform=${platform}&deviceId=${d}`];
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
/** One answer read ahead for the page that probably comes next (handy/live/speed.ts, OFF): used once and within the same minute, like the others. */
export function put(path: string, v: any, acct: string, now = Date.now()) { if (v === null || v === undefined || held.has(path)) return; if (held.size >= 40) return; held.set(path, { v, at: now, acct, early: true }); }
/** Something was changed on the server: what was read ahead may be old. */
export function dropEarly() { for (const [k, e] of [...held]) if (e.early) held.delete(k); }
let waiting: { acct: string; paths: Set<string>; p: Promise<unknown> } | null = null;
/** While /bootstrap?with=… is on its way, a screen asking one of its paths waits for it instead of racing it. */
export function expect(paths: string[], acct: string, p: Promise<unknown>) {
  const w = { acct, paths: new Set(paths), p }; waiting = w;
  p.catch(() => {}).finally(() => { if (waiting === w) waiting = null; });
}
export function wants(path: string, acct: string): boolean { const e = held.get(path); if (e?.early && Date.now() - e.at >= TTL_MS) held.delete(path);      // read ahead and never used
  return held.has(path) || (!!waiting && waiting.acct === acct && waiting.paths.has(path)); }
export async function takeAsync(path: string, acct: string): Promise<{ hit: boolean; v?: any }> {
  const w = waiting; if (!held.has(path) && w && w.acct === acct && w.paths.has(path)) await w.p.catch(() => {});
  return take(path, acct);
}
export function clear() { held = new Map(); waiting = null; }
export const size = () => held.size;
