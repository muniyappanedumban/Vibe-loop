// What the Reports desk asks the server for. Pure; test/shopReports.test.ts.
export type Asked = { name: string; kind: string; day: string; to: string; state: string; district: string; service: string };
export const KINDS: [string, string][] = [['day', 'Day'], ['week', 'Week'], ['month', 'Month'], ['year', 'Year'], ['gstyear', 'Year from April'], ['dates', 'Own dates']];
export const FILES: [string, string][] = [['csv', 'CSV'], ['xlsx', 'Excel'], ['pdf', 'PDF']];
/** The address after /admin/shop/reports/, or null while something is missing. A filter this report doesn't have is never sent. */
export function reportQuery(f: Asked, byPlace: boolean, services: string[]): string | null {
  if (!f.name || !f.day || (f.kind === 'dates' && (!f.to || f.to < f.day))) return null;
  const q = new URLSearchParams({ kind: f.kind, day: f.day });
  if (f.kind === 'dates') q.set('to', f.to);
  if (byPlace && f.state) { q.set('state', f.state); if (f.district) q.set('district', f.district); }
  if (services.includes(f.service)) q.set('service', f.service);
  return `${encodeURIComponent(f.name)}?${q}`;
}
