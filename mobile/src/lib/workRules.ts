// My work (employees) and Institutions: what the two pages work out themselves (server: backend/app/employees.py, institutions.py).
import { date } from './locale';
export type Rec = { id: string; kind: 'day' | 'shift' | 'leave' | 'expense' | 'task' | 'note' | 'pay'; day: string; state: 'open' | 'done' | 'yes' | 'no'; what?: string; in?: number; out?: number; start?: string; end?: string; until?: string; halfDay?: boolean; answer?: string; amount?: number; bill?: boolean; report?: string; basic?: number; extra?: number; less?: number; total?: number; at: number };
export type Job = { id: string; brand: string; brandName: string; job: string; state: 'invited' | 'working' | 'paused' | 'left' | 'taken_back'; number?: string | null; department?: string; branch?: string; place?: string; joined?: string; contact: { name: string; phone: string; how?: string } | null; records: Rec[] };
const DAY = 86_400_000;

/** The last day of some days of leave that begin on `day`. */
export const lastDay = (day: string, days: number): string => new Date(Date.parse(`${day}T00:00:00Z`) + (Math.max(1, days) - 1) * DAY).toISOString().slice(0, 10);
/** The day that runs now: somebody came and has not left yet. The server forgets an open day after 18 hours, so does the page. */
export const openDay = (rs: Rec[], now: number): Rec | null => rs.find(r => r.kind === 'day' && r.state === 'open' && r.at > now - 18 * 3_600_000) ?? null;
/** What somebody can still take back: everything but an invitation and what is taken back already. */
export const canTakeBack = (s: Job['state']): boolean => s === 'working' || s === 'paused' || s === 'left';
/** Pay records and agreed expenses stay in the books after a yes is taken back. */
export const staysAfter = (rs: Rec[]): number => rs.filter(r => r.kind === 'pay' || (r.kind === 'expense' && r.state === 'yes')).length;
export const phoneOk = (s: string): boolean => /^\+?[0-9 ]{7,16}$/.test(s.trim());
/** A count of the report: null is a group that is too small to show. */
export const countWord = (n: number | null | undefined, small: number, $t: (k: string, d: string) => string): string => (n === null || n === undefined ? $t('app.inst.few', 'Fewer than {n}').replace('{n}', String(small)) : String(n));
export const departmentsOf = (s: string): string[] => [...new Set(s.split('\n').map(x => x.trim().slice(0, 60)).filter(Boolean))].slice(0, 100);
/** November 2026, in the phone's language. */
export const monthWord = (day: string): string => date(new Date(`${day.slice(0, 7)}-15T06:30:00Z`), { timeZone: 'Asia/Kolkata', month: 'long', year: 'numeric' });
