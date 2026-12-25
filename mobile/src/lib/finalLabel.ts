// "Estimated" or "Final" beside a number (features.finalLabels, OFF). Only what the server says is closed is final: a month of income
// (GET /me/income → closed) and the India days before the ad report's closedBefore. A campaign's reach is final once the campaign has ended. Pure.
export type FinalWord = 'final' | 'estimated';
/** A day of the ad report ("YYYY-MM-DD"): final when it is before the first day that isn't closed; no answer from the server = no label. */
export const dayWord = (day: string, closedBefore?: string | null): FinalWord | null => !closedBefore ? null : day < closedBefore ? 'final' : 'estimated';
/** Reach counts different people: it can still grow while the campaign may run. */
export const reachWord = (status: string, closedBefore?: string | null): FinalWord | null => !closedBefore ? null : ['completed', 'cancelled', 'archived', 'rejected'].includes(status) ? 'final' : 'estimated';
/** Income of a period: the server says whether all its months are closed; no answer = no label. */
export const incomeWord = (closed?: boolean | null): FinalWord | null => (typeof closed === 'boolean' ? (closed ? 'final' : 'estimated') : null);
