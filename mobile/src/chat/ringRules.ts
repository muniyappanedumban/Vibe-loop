// Friend rings (features.friendRings, OFF): each day the ring round a friend closes when both wrote that day: one half is mine, one is theirs. Nothing is lost when it stays open.
// It reads the same day numbers as the Chat Flame (server, routes_micro.bump_flame). No phone and no network here (test/friendRings.test.ts).
const DAY = 86_400_000;
export const dayNo = (ms: number) => Math.floor(ms / DAY);      // the server's day: a new one starts at 5:30 in the morning in India
export type Halves = { me: boolean; them: boolean };
type Friend = { id: string; /** the last day I wrote to them, and they to me */ wrote?: [number | null, number | null] };
type Chat = { id: string; group: boolean; request?: boolean; members: { id: string }[]; last?: { from: string; at: number; kind?: string } | null };
/** What the server said, and what the chat itself already shows (a message sent a moment ago). */
export function halves(f: Friend, c: Chat | null, now: number): Halves {
  const d = dayNo(now), l = c?.last && c.last.kind !== 'system' && dayNo(c.last.at) === d ? c.last.from : null;
  return { me: f.wrote?.[0] === d || l === 'me', them: f.wrote?.[1] === d || l === f.id };
}
/** Friends with a ring: only chats that stand in the open list anyway, in its order; so an archived, locked or hidden chat never shows here. */
export function rings<C extends Chat, F extends Friend>(list: C[], friends: F[], now: number, most = 8): { c: C; f: F; h: Halves }[] {
  const by = new Map(friends.map(f => [f.id, f])), out: { c: C; f: F; h: Halves }[] = [];
  for (const c of list) { const f = !c.group && !c.request && c.members.length === 1 ? by.get(c.members[0]!.id) : undefined; if (f?.wrote) out.push({ c, f, h: halves(f, c, now) }); if (out.length >= most) break; }
  return out;
}
