// C/8: Indian holidays inside a campaign's dates (GET /holidays, the list staff keep). Pure; OFF unless features.holidayDates is exactly true.
export type Holiday = { date: string; name: string; kind: 'public' | 'festival' };
export const holidaysOn = (f: Record<string, unknown> | null | undefined) => f?.holidayDates === true;
/** start and end as the form holds them (India time, 2026-08-15T10:00). Without an end: that one day, or `days` days. */
export function holidaysBetween(all: Holiday[], start: string, end?: string, days = 1): Holiday[] {
  const a = start.slice(0, 10), t = Date.parse(a + 'T00:00:00Z'); if (Number.isNaN(t)) return [];
  const b = end ? end.slice(0, 10) : new Date(t + (Math.max(1, days) - 1) * 86_400_000).toISOString().slice(0, 10);
  return all.filter(h => h.date >= a && h.date <= b);
}
export const holidayDay = (d: string) => new Date(d + 'T00:00:00Z').toLocaleDateString('en-IN', { day: 'numeric', month: 'short', timeZone: 'UTC' });
export function holidayText(hs: Holiday[]): string {
  const names = hs.slice(0, 4).map(h => `${h.name} (${holidayDay(h.date)})`).join(', ');
  return hs.length ? `Holidays in these dates: ${names}${hs.length > 4 ? ` and ${hs.length - 4} more` : ''}.` : '';
}
