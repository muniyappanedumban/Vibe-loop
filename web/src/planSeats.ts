// More people on a plan, at the steps staff typed (server plan_seats.py, planSeatSteps, OFF). Pure; the app has the same (mobile/src/lib/planSeats.ts). Only the server counts a price.
export type SeatStep = { from: number; to: number; price: { amount: number; display: string } };
export type MoreSeats = { included: number; most: number; kind: 'graduated' | 'volume'; steps: SeatStep[] };
export type SeatQuote = { extra: number; people: number; amount: number; display: string; seats: { amount: number; display: string } };

export const isMore = (x: any): x is MoreSeats => !!x && Number.isInteger(x.most) && x.most > 0 && Array.isArray(x.steps) && x.steps.length > 0 && x.steps.every((s: any) => Number.isInteger(s?.from) && Number.isInteger(s?.to) && typeof s?.price?.display === 'string');
export const isSeatQuote = (x: any): x is SeatQuote => !!x && Number.isInteger(x.extra) && Number.isInteger(x.amount) && typeof x.display === 'string' && typeof x.seats?.display === 'string';
/** A whole number between 0 and the most, whatever is typed. */
export const within = (n: number, most: number): number => Math.max(0, Math.min(most, Math.trunc(n) || 0));
export const span = (s: { from: number; to: number }): string => (s.from === s.to ? `Person ${s.from}` : `Person ${s.from} to ${s.to}`);
/** The price is only good for the number it was asked for: an answer that comes late is not shown. */
export const fits = (q: SeatQuote | null, n: number): q is SeatQuote => !!q && q.extra === n;
