/** What the server read on a bill. due: as it stands on the paper. */
export type BillRead = { read: boolean; amount?: number | null; due?: string | null; payee?: string | null; say?: string };
const MONTHS = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'];
/** "5/1/27", "05-Jan-2027", "5 January 2027" -> "05-01-2027", the way the form writes a day (day first, as in India). Not a real day: empty, the person types it. */
export function billDay(due: string | null | undefined): string {
  const m = /^\s*(\d{1,2})[-/. ]([a-z]{3,9}|\d{1,2})[-/. ](\d{4}|\d{2})\s*$/i.exec(due ?? ''); if (!m) return '';
  const d = Number(m[1]), mo = /^\d/.test(m[2]) ? Number(m[2]) : MONTHS.indexOf(m[2].slice(0, 3).toLowerCase()) + 1, y = Number(m[3].length === 2 ? `20${m[3]}` : m[3]); const x = new Date(Date.UTC(y, mo - 1, d));
  return mo >= 1 && mo <= 12 && x.getUTCDate() === d && x.getUTCMonth() === mo - 1 ? `${String(d).padStart(2, '0')}-${String(mo).padStart(2, '0')}-${y}` : '';
}
