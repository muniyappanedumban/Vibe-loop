/** Signed out: the same totals as GET /me/creator/analytics, from the posts this person made on this phone. */
type P = { id: string; text: string; views: number; shares: number; reactions: Record<string, number>; comments: unknown[] };
export function ownTotals(ps: P[]) {
  const sum = (f: (p: P) => number) => ps.reduce((a, p) => a + f(p), 0);
  const views = sum(p => p.views), reactions = sum(p => Object.values(p.reactions).reduce((a, b) => a + b, 0)), comments = sum(p => p.comments.length), shares = sum(p => p.shares);
  return { totals: { views, reactions, comments, shares, saves: 0, posts: ps.length, engagementRate: views ? (reactions + comments + shares) / views : null }, topPosts: [...ps].sort((a, b) => b.shares - a.shares).slice(0, 5) };
}
