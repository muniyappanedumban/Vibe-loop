// More people on a plan, at a price by number (server plan_seats.planSeatSteps, OFF). What it costs is counted by the server only; here are the words' numbers and the checks of an answer.
// No imports of the app: test/planSeats.test.ts.
export type SeatStep = { from: number; to: number; price: { amount: number; display: string } };
export type MoreSeats = { included: number; most: number; kind: 'graduated' | 'volume'; steps: SeatStep[] };
export type SeatQuote = { extra: number; people: number; amount: number; display: string; seats: { amount: number; display: string } };
export type SeatsMine = { included: number; extra: number; next: number | null; most: number };

export const isMore = (x: any): x is MoreSeats => !!x && Number.isInteger(x.most) && x.most > 0 && Array.isArray(x.steps) && x.steps.length > 0 && x.steps.every((s: any) => Number.isInteger(s?.from) && Number.isInteger(s?.to) && typeof s?.price?.display === 'string');
export const isSeatQuote = (x: any): x is SeatQuote => !!x && Number.isInteger(x.extra) && Number.isInteger(x.amount) && typeof x.display === 'string' && typeof x.seats?.display === 'string';
/** A whole number between 0 and the most, whatever is typed or tapped. */
export const within = (n: number, most: number): number => Math.max(0, Math.min(most, Math.trunc(n) || 0));
/** "1 to 5", or "1" for a step of one. */
export const span = (s: { from: number; to: number }, words: string): string => (s.from === s.to ? String(s.from) : words.replace('{a}', String(s.from)).replace('{b}', String(s.to)));
/** The price is only good for the number it was asked for: an answer that comes late is not shown. */
export const fits = (q: SeatQuote | null, n: number): boolean => !!q && q.extra === n;
/** How many are chosen for the next payment. */
export const nextOf = (m: SeatsMine): number => m.next ?? m.extra;
