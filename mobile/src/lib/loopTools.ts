// Loop extras (features.loopExtras, OFF): pure parts, tested.
export type Report = { loop: { title: string; members: number }; score: number | null; versions: Record<string, { title?: string; score: number | null; reactions: Record<string, number> }>; exits: Record<string, number> };
/** The hours with the most reactions, at most three. */
export function busiest(days: string[], grid: number[][], top = 3): { day: string; hour: number; n: number }[] {
  return grid.flatMap((row, d) => row.map((n, hour) => ({ day: days[d], hour, n }))).filter(x => x.n > 0).sort((a, b) => b.n - a.n).slice(0, top);
}
/** What the share sheet gets: counts only. Members wrote their notes for the creator, so no note and no name leaves the Loop. */
export function reportText(r: Report, word: (kind: string) => string): string {
  const score = (n: number | null) => (n === null ? 'no score yet' : `score ${n}`);
  return [`${r.loop.title}: ${r.loop.members} members, ${score(r.score)}`, ...Object.entries(r.versions).map(([v, x]) =>
    `Version ${v}: ${score(x.score)}${Object.keys(x.reactions).length ? ` (${Object.entries(x.reactions).map(([k, n]) => `${word(k)} ${n}`).join(', ')})` : ''}`)].join('\n');
}
/** The creator is never a member of their own Loop, and the server shows a Loop to nobody else. */
export const ownsLoop = (l: { members: { id: string }[] }, me: string | null) => !!me && !l.members.some(m => m.id === me);
export const EXIT: Record<string, string> = { too_many: 'Too many Loops', not_relevant: 'Not for me', no_time: 'No time', privacy: 'Privacy', other: 'Something else' };
