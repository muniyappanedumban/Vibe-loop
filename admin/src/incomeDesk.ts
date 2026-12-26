// Creators' income: the words and checks of the desk. No imports (test/incomeDesk.test.ts). The server keeps paise; ads are in basis points.
export const rupees = (p: number | null | undefined): string => (typeof p === 'number' && Number.isFinite(p) ? (p < 0 ? '−₹' : '₹') + (Math.abs(p) / 100).toLocaleString('en-IN', { minimumFractionDigits: p % 100 ? 2 : 0, maximumFractionDigits: 2 }) : '—');
/** "20", "0.5" → hundredths (paise, or basis points of a percent); anything else is nothing, never a guess. */
export const hundredths = (s: string): number | null => (/^\d{1,9}(\.\d{1,2})?$/.test(s.trim()) ? Math.round(Number(s.trim()) * 100) : null);
/** An empty box is "no limit typed" (the part stays off); a wrong one can't be sent. */
export const optional = (s: string): number | null | undefined => { if (!s.trim()) return null; const n = hundredths(s); return n ? n : undefined; };
export const amountWords = (source: string, amount: number): string => (source === 'ads' ? `${amount / 100}% of the ad` : `${rupees(amount)} for 1,000`);
export const WHO: [string, string][] = [['everyone', 'Everyone'], ['place', 'A state'], ['plan', 'A plan'], ['level', 'A level'], ['group', 'A group or special edition'], ['person', 'One person'], ['campaign', 'A campaign']];
export type Choices = Partial<Record<string, { id: string; name: string }[]>>;
/** Who an amount is for, by name. A state, plan or level that isn't in the list fits nobody: said, so it can be ended. */
export const whoWords = (who: string, id: string, c: Choices | undefined): string => { const l = c?.[who]; if (!l) return id; const x = l.find(y => y.id.toLowerCase() === id.toLowerCase()); return x ? x.name : `${id} (not known, so it counts for nobody)`; };
export const KINDS: [string, string][] = [['any', 'Anything'], ['video', 'Videos'], ['short', 'Short videos'], ['long', 'Long videos'], ['premium', 'Paid videos'], ['post', 'Posts'], ['story', 'Stories'], ['live', 'Live'], ['watch', 'Minutes watched']];
/** A day typed in the desk is a day in India. */
export const dayMs = (d: string): number | null => (/^\d{4}-\d\d-\d\d$/.test(d) ? Date.parse(`${d}T00:00:00+05:30`) : null);
export const indiaMonth = (now: number, back = 0): string => { const d = new Date(now + 19_800_000); return new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() - back, 1)).toISOString().slice(0, 7); };
/** Why nothing is earned now, in the order to put it right. */
export const missing = (r: { dayMax: number | null; monthMax: number | null }, rates: { source: string; state: string }[], budgets: { name: string; source: string }[]): string[] => [
  ...(r.dayMax && r.monthMax ? [] : ['Type the most one person can earn in a day and in a month.']),
  ...(rates.some(x => x.state === 'now') ? [] : ['Type an amount. Until then nothing is earned.']),
  ...[...new Set(rates.filter(x => x.state !== 'ended').map(x => x.source))].filter(s => !budgets.some(b => b.name === s)).map(s => `Type a budget for ${s === 'ads' ? 'the share of ads' : s}.`)];
