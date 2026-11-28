// CAT10K client side: an entry is off for this app when any level of its chain ("*", module, section, item) is listed in
// /app-config catalog.off[app]. Same rule as backend/app/catalog10k.py — the server stays authoritative (require_on).
import { useConfig } from './config';

export const itemId = (m: number, a: number, p: number) => String((m - 1) * 100 + (a - 1) * 10 + p).padStart(5, '0');
export function chain(iid: string) {
  const n = Number(iid) - 1; const m = Math.floor(n / 100) + 1; const a = Math.floor((n % 100) / 10) + 1;
  const mk = `M${String(m).padStart(3, '0')}`; return ['*', mk, `${mk}.A${String(a).padStart(2, '0')}`, iid];
}
export function catalogOn(iid: string, app: 'hush' | 'glow', off?: Record<string, string[]>) {
  const list = new Set((off ?? (useConfig.getState().cfg as any).catalog?.off ?? {})[app] ?? []);
  return !chain(iid).some(k => list.has(k));
}
export function useCatalogOn(iid: string, app: 'hush' | 'glow') {
  const off = useConfig(s => (s.cfg as any).catalog?.off);
  return catalogOn(iid, app, off);
}
