// Sums for components/MoneyTop.tsx, without a phone, so they can be tested.
import { startsAgain, wasPaid, wentWrong, type Phase } from './paySay';
export type RingTone = 'good' | 'wait' | 'bad';
export type Piece = { name: string; value: number };
/** What a bar can show: real amounts above nought, the largest first. */
export const pieces = (l: Piece[]): Piece[] => l.filter(p => Number.isFinite(p.value) && p.value > 0).sort((a, b) => b.value - a.value);
/** Only a payment that was really confirmed closes the ring. */
export const ringOf = (p: Phase): { full: number; tone: RingTone } => (wasPaid(p) ? { full: 1, tone: 'good' } : wentWrong(p) || startsAgain(p) ? { full: 0.35, tone: 'bad' } : { full: p === 'unpaid' ? 0.25 : 0.7, tone: 'wait' });
/** A request to get money back, a check of payout details: the server's own words for the state. An unknown one never looks finished. */
export const stateOf = (s: string): { full: number; tone: RingTone } => (s === 'refunded' || s === 'verified' ? { full: 1, tone: 'good' } : s === 'rejected' || s === 'failed' ? { full: 0.35, tone: 'bad' } : { full: s === 'approved' || s === 'pending' ? 0.7 : 0.3, tone: 'wait' });
/** How much of a shared cost is settled. */
export const settledOf = (l: { share: number; settled: boolean }[]): number => { const all = l.reduce((a, x) => a + x.share, 0); return all > 0 ? l.reduce((a, x) => a + (x.settled ? x.share : 0), 0) / all : 0; };
