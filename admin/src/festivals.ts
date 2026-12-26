/* C/30: ready-made festival colours for the theme schedule, plus its date rules. Pure, so it can be tested. Dates are never guessed: the
   admin sets them each year. Colours are checked again for readable text by the server when saved.
   Never the three colours of the flag: the two national days have dark blue and gold. */
export type FestTheme = { key: string; name: string; startAt: number; endAt: number; zones?: string[]; enabled?: boolean; theme: Record<string, unknown> };
export const FESTIVALS: readonly [key: string, name: string, accent: string, second: string][] = [
  ['pongal', 'Pongal', '#2E7D32', '#F9A825'], ['republic-day', 'Republic Day', '#1F2F6B', '#C9962B'], ['holi', 'Holi', '#D81B60', '#8E24AA'],
  ['ugadi', 'Ugadi', '#558B2F', '#FBC02D'], ['baisakhi', 'Baisakhi', '#EF6C00', '#FDD835'], ['bihu', 'Bihu', '#C62828', '#F9A825'],
  ['eid', 'Eid', '#00695C', '#C9A227'], ['independence-day', 'Independence Day', '#1B4B8F', '#C9962B'], ['onam', 'Onam', '#B26A00', '#2E7D32'],
  ['ganesh-chaturthi', 'Ganesh Chaturthi', '#E65100', '#C62828'], ['navratri', 'Navratri', '#AD1457', '#EF6C00'], ['durga-puja', 'Durga Puja', '#B71C1C', '#F9A825'],
  ['diwali', 'Diwali', '#FF9933', '#FFD700'], ['christmas', 'Christmas', '#C62828', '#2E7D32'],
];
const DAY = 86_400_000, IST = 5.5 * 3_600_000;
/** Midnight in India at the start of a YYYY-MM-DD day, in ms; null for anything that isn't a real day. */
export function dayIST(d: string): number | null {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(d)) return null;
  const t = Date.parse(d + 'T00:00:00Z'); return Number.isFinite(t) && new Date(t).toISOString().slice(0, 10) === d ? t - IST : null;
}
export const showDay = (ms: number) => new Date(ms + IST).toISOString().slice(0, 10);
/** A new schedule row, OFF, from first to last day inclusive. A sentence when the dates can't be used. */
export function festRow(key: string, first: string, last: string, zones: string[], taken: readonly string[]): FestTheme | string {
  const f = FESTIVALS.find(x => x[0] === key), a = dayIST(first), b = dayIST(last);
  if (!f) return 'Choose a festival.'; if (a === null || b === null) return 'Choose the first and last day.';
  if (b < a) return 'The last day is before the first day.'; if (b + DAY - a > 60 * DAY) return 'A festival theme runs for at most 60 days.';
  const id = `${key}-${first.slice(0, 4)}`; let k = id, n = 2; while (taken.includes(k)) k = `${id}-${n++}`;
  return { key: k, name: f[1], startAt: a, endAt: b + DAY, zones, enabled: false, theme: { social: { accent: f[2], gradient: [f[2], f[3]] } } };
}
