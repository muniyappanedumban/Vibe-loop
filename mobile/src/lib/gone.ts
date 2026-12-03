// What leaves the screen, every store and what waits to be sent, once the server has said that somebody is blocked. Pure: each function gives a new state and touches nothing else.
const at = (x: any): string | undefined => (typeof x === 'string' ? x : x?.id);
export function withoutSocial(s: any, id: string): any {
  const drop = (l: any) => (Array.isArray(l) ? l.filter((x: any) => at(x?.by) !== id) : l);
  return { blocked: [...new Set([...(s.blocked ?? []), id])], following: (s.following ?? []).filter((x: string) => x !== id), requested: (s.requested ?? []).filter((x: string) => x !== id),
    posts: (drop(s.posts) ?? []).map((p: any) => (Array.isArray(p.comments) && p.comments.some((c: any) => at(c?.by) === id) ? { ...p, comments: drop(p.comments) } : p)),
    sparks: drop(s.sparks) ?? [], lives: drop(s.lives) ?? [], creators: (s.creators ?? []).filter((c: any) => c.id !== id),
    chats: (s.chats ?? []).filter((c: any) => c.group || !(c.members ?? []).includes(id)) };
}
/** Hush. Their 1:1 chat leaves the list (it stays on the server, as when it is opened again after unblocking); group chats stay, their words in them too: a group is not theirs. */
export function withoutChat(s: any, id: string): { patch: any; convs: string[] } {
  const one = (c: any) => !c.group && (c.members ?? []).some((m: any) => m.id === id); const gone = (s.convs ?? []).filter(one).map((c: any) => c.id); const cut = (o: any) => Object.fromEntries(Object.entries(o ?? {}).filter(([k]) => !gone.includes(k)));
  return { convs: gone, patch: { convs: (s.convs ?? []).filter((c: any) => !one(c)), msgs: cut(s.msgs), older: cut(s.older), friends: (s.friends ?? []).filter((f: any) => f.id !== id),
    incoming: (s.incoming ?? []).filter((r: any) => r.from?.id !== id), outgoing: (s.outgoing ?? []).filter((r: any) => r.to?.id !== id), statuses: (s.statuses ?? []).filter((x: any) => at(x.by) !== id) } };
}
/** What waits to be sent to them stops, and says so; it isn't thrown away: the person wrote it. Other accounts' items are nobody's business here. */
export const STOPPED = 'Not sent: you blocked this person.';
export const withoutOutbox = (items: any[], account: string | null, convs: string[]): any[] => items.map(i => (i.account === account && convs.some(c => i.path === `/conv/${c}/messages` || i.path?.startsWith(`/conv/${c}/`)) ? { ...i, status: 'failed', error: STOPPED, errorStatus: 403, nextAt: undefined } : i));
/** Notices that name them. One whose person isn't known stays. */
export const withoutNotices = (l: any[], id: string): any[] => l.filter(n => ![n.by, n.userId, n.actorId, n.params?.userId, n.params?.by, n.params?.from].some(x => at(x) === id) && !(['CreatorProfile', 'VibeID'].includes(n.route) && n.params?.id === id));
/** Lists a screen holds itself: filtered each time they're drawn. `by`/`user`/`author` is whose thing it is; a person's own row (type "people") is found by its id. */
export const isGone = (blocked: string[] | undefined, x: any): boolean => [at(x?.by), x?.user?.id, x?.author?.id, x?.type === 'people' ? x?.id : undefined].some(i => !!i && (blocked ?? []).includes(i));
export const shown = <X,>(blocked: string[] | undefined, l: X[] | null | undefined): X[] => (l ?? []).filter(x => !isGone(blocked, x));
