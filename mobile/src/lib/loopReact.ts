/** Who may react to a Loop, and in what order reactions are drawn. No imports (test/loopReact.test.ts). */
type R = { memberId?: string; version: string; at: number; anonymous?: boolean; mine?: boolean };
type L = { status: string; members: { id: string }[]; reactions: R[]; drafts: { version: string }[] };
/** An older server has no `mine`: mine is then told by my own id. */
export function canReact(l: L, me: string | null, ver: string): 'yes' | 'notMember' | 'closed' | 'done' {
  if (!me || !l.members.some(m => m.id === me)) return 'notMember';
  if (l.status !== 'testing') return 'closed';
  const v = l.drafts.some(d => d.version === ver) ? ver : l.drafts[0]?.version;
  return l.reactions.some(r => (r.mine === true || r.memberId === me) && r.version === v) ? 'done' : 'yes';
}
/** Named ones newest first, then the anonymous ones in an order that has nothing to do with time. */
export function newestFirst<T extends R & { kind: string; text: string }>(rs: readonly T[]): T[] {
  const key = (r: T) => `${r.version}|${r.kind}|${r.text}`;
  return [...rs.filter(r => !r.anonymous).sort((a, b) => b.at - a.at), ...rs.filter(r => r.anonymous).sort((a, b) => (key(a) < key(b) ? -1 : key(a) > key(b) ? 1 : 0))];
}
