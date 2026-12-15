// One period for the money pages: the dates picked on one page are there on the next (this browser tab only).
import { useState } from 'react';
const KEY = 'vl-money-period'; const DAY = /^\d{4}-\d{2}-\d{2}$/;
export type Period = { from: string; to: string };
/** What was kept, or the usual dates when nothing (or something unreadable or back to front) was kept. */
export function keptPeriod(raw: string | null, usual: Period): Period {
  try { const v = JSON.parse(raw ?? 'null'); return v && DAY.test(v.from) && DAY.test(v.to) && v.from <= v.to ? { from: v.from, to: v.to } : usual; } catch { return usual; }
}
export function usePeriod(usual: Period) {
  const [p, setP] = useState<Period>(() => { try { return keptPeriod(sessionStorage.getItem(KEY), usual); } catch { return usual; } });
  const set = (x: Partial<Period>) => { const n = { ...p, ...x }; setP(n); try { sessionStorage.setItem(KEY, JSON.stringify(n)); } catch { /* private window: kept for this page only */ } };
  return [p, set] as const;
}
/** The last day of a YYYY-MM month. */
export const lastDay = (month: string) => new Date(Date.UTC(+month.slice(0, 4), +month.slice(5, 7), 0)).toISOString().slice(0, 10);
