// LoopVib Business step 4: the pure parts of the numbers, reviews and customers screens, for node tests.
export type Totals = { visit: number; call: number; directions: number; message: number };
export type Numbers = { days: number; total: Totals; perDay: ({ day: string } & Totals)[]; followers: number; note: string };
export type Review = { id: string; rating: number; text: string; at: number; author: { name: string; handle: string } | null; reply: { text: string; at: number } | null };
export type Customer = { id: string; name: string; handle: string; convId: string; messages: number; lastAt: number; answered: boolean };

/** "20261214" → "14 Dec". */
export const dayLabel = (d: string) => `${+d.slice(6, 8)} ${['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][+d.slice(4, 6) - 1] ?? ''}`;
/** Bar heights 0..1 against the busiest day; all zero stays zero (no invented shape). */
export const bars = (n: Numbers, k: keyof Totals): number[] => { const top = Math.max(0, ...n.perDay.map(d => d[k])); return n.perDay.map(d => (top ? d[k] / top : 0)); };
export const stars = (n: number) => '★'.repeat(Math.max(0, Math.min(5, Math.round(n)))) + '☆'.repeat(5 - Math.max(0, Math.min(5, Math.round(n))));
/** People still waiting for an answer come first, then the newest. */
export const waitingFirst = (items: Customer[]): Customer[] => [...items].sort((a, b) => Number(a.answered) - Number(b.answered) || b.lastAt - a.lastAt);
export function ago(at: number, now: number): string { const m = Math.max(0, Math.floor((now - at) / 60000)); return m < 60 ? `${m} min` : m < 1440 ? `${Math.floor(m / 60)} h` : `${Math.floor(m / 1440)} d`; }
