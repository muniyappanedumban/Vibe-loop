// R187: the screen each search result opens. Only kinds with one clear screen; the rest stay as rows (no guessed screen).
export type Target = { name: string; params: { id: string } };

const BY_KIND: Record<string, string> = {
  people: 'CreatorProfile', creators: 'CreatorProfile',
  posts: 'PostDetail', flicks: 'PostDetail',
  groups: 'GroupInfo',
  jobs: 'JobDetail',
  products: 'ProductView',
  events: 'LiveRoom',
};

export const OPENS = Object.keys(BY_KIND);

export function resultRoute(kind: string, item: { id?: unknown } | null | undefined): Target | null {
  const name = BY_KIND[kind]; const id = item?.id;
  return name && typeof id === 'string' && id ? { name, params: { id } } : null;
}
