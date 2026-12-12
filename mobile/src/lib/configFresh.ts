// Platform audit 12 Dec (vibeloop7): an admin change reaches an app that stays open. Each API answer carries X-Config-Version;
// when it is newer than the config this app holds, the config is loaded again (once at a time, at most every MIN_GAP_MS).
export const MIN_GAP_MS = 15_000;
export function newer(header: string | null | undefined, have: number | null | undefined): boolean {
  const v = parseInt(String(header ?? ''), 10); return Number.isFinite(v) && v > 0 && v > (Number(have) || 0);
}
let busy = false, last = 0;
export function noteConfigVersion(header: string | null, path: string) {
  if (path.startsWith('/app-config')) return;      // the config answer itself sets the version
  const { useConfig, loadConfig } = require('./config');
  if (busy || Date.now() - last < MIN_GAP_MS || !newer(header, useConfig.getState().cfg.version)) return;
  busy = true; last = Date.now(); loadConfig().finally(() => { busy = false; });
}
