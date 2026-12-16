/** Reach in one sentence: people it was offered to, people whose app drew it, people who looked at it. Counted, never estimated. */
export const reachLine = (p: { offered: number; drawn: number; seen: number }): string => {
  const pc = (n: number) => p.offered ? ` (${Math.round(100 * Math.min(n, p.offered) / p.offered)}%)` : '';
  return `Offered to ${p.offered} ${p.offered === 1 ? 'person' : 'people'}. Shown on the screen of ${p.drawn}${pc(p.drawn)}. Looked at by ${p.seen}${pc(p.seen)}.`;
};
