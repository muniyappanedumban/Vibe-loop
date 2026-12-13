// "Your algorithm": what one tap changes, and which topics a search shows. No imports: the tests run it as it is.
export type Topic = { id: string; name: string; icon?: string | null; parent?: string | null };
export type Picks = { more: string[]; less: string[] };
/** Tapping the list a topic is already in takes it out; a topic is in one list at most. */
export function pick(p: Picks, id: string, to: 'more' | 'less'): Picks {
  const had = p[to].includes(id); const more = p.more.filter(x => x !== id), less = p.less.filter(x => x !== id);
  if (!had) (to === 'more' ? more : less).push(id);
  return { more, less };
}
export const count = (p: Picks) => p.more.length + p.less.length;
/** A topic already chosen can always be moved or taken out; a new one only while there is room. */
export const room = (p: Picks, id: string, max: number) => p.more.includes(id) || p.less.includes(id) || count(p) < max;
export function find(topics: Topic[], q: string): Topic[] {
  const w = q.trim().toLowerCase(); if (!w) return topics;
  const hit = topics.filter(t => t.name.toLowerCase().includes(w)); const first = (t: Topic) => (t.name.toLowerCase().startsWith(w) ? 0 : 1);
  return [...hit].sort((a, b) => first(a) - first(b));
}
/** The server's lists hold ids; one it no longer knows is left out. */
export const byId = (topics: Topic[], ids: string[]): Topic[] => ids.map(i => topics.find(t => t.id === i)).filter((t): t is Topic => !!t);
