/** L1330 Tribe Polls (features.townPolls, OFF): pure rules for polls inside a Hood. The server checks everything again. */
export type TownPoll = { id: string; q: string; options: { text: string; votes: number }[]; myVote: number | null | undefined; total: number; closesAt?: number | null; closed: boolean; mine: boolean };
export const pollPct = (votes: number, total: number) => (total > 0 ? Math.round((votes * 100) / total) : 0);
export const canVote = (p: TownPoll, now: number) => !p.closed && !(p.closesAt && p.closesAt <= now) && (p.myVote === null || p.myVote === undefined);
/** Options typed in the composer: trimmed, empties dropped; a poll needs 2-6. */
export const cleanOptions = (xs: string[]) => xs.map(x => x.trim()).filter(Boolean).slice(0, 6);
export const pollReady = (q: string, xs: string[]) => q.trim().length > 0 && cleanOptions(xs).length >= 2;
/** Close time from a choice of hours (0 = no close time). */
export const closesAtFrom = (hours: number, now: number) => (hours > 0 ? now + hours * 3_600_000 : null);
