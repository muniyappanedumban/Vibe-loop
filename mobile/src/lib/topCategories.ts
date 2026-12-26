// Top categories of the search (backend/app/search_categories.py, features.searchCategories, OFF): what each one opens and what is said beside it.
// Pure; test/topCategories.test.ts. The order and the numbers are the server's.
export type Why = '' | 'first' | 'trending' | 'top' | 'new' | 'popular';
export type Cat = { id: string; where: string; key: string; name: string; in: string; of?: string | null; n: number; why: Why; icon?: string; inside?: number };
export type Fits = { fits: Cat[]; related: Cat[] };
export type Lists = Partial<Record<'first' | 'popular' | 'trending' | 'new' | 'top' | 'you', Cat[]>>;
export const ORDER: (keyof Lists)[] = ['popular', 'trending', 'new', 'top', 'you', 'first'];

/** The screen of a category, or words and a tab for this same search when its things are shown here (posts and businesses). null: this app has no place for it. */
export type Goes = { name: string; params: Record<string, string> } | { q: string; tab: string } | null;
const SORT: Partial<Record<Why, string>> = { new: 'new', top: 'stars', trending: 'trending' };
export function goes(c: Cat, words = ''): Goes {
  const q: Record<string, string> = c.inside && words.trim() ? { q: words.trim() } : {};      // it holds what was searched: the words stay
  if (c.where === 'shop') return { name: 'ShopSearch', params: { kind: c.key, ...q, ...(SORT[c.why] && !c.inside ? { sort: SORT[c.why]! } : {}) } };
  if (c.where === 'job') return { name: 'Jobs', params: { category: c.key, label: c.name, ...q } };
  if (c.where === 'group') return { name: 'PublicGroups', params: { category: c.key } };
  if (c.where === 'home') return { name: 'HomeServices', params: { kind: c.key } };
  if (c.where === 'learn') return { name: 'LearnRouteList', params: { id: c.key, name: c.name } };
  return c.where === 'post' ? { q: c.name, tab: 'posts' } : c.where === 'biz' ? { q: c.key, tab: 'businesses' } : null;
}
/** The categories this app can open, each name once per part. */
export const canOpen = (l: Cat[] | undefined): Cat[] => (l ?? []).filter(c => goes(c) !== null);
/** The rows of the empty page: only those that say something; "popular" is there as soon as anything is. */
export const tabsOf = (l: Lists | null | undefined) => ORDER.filter(k => canOpen(l?.[k]).length > 0);
/** What stands small under the name: where it belongs and how much is there. */
export const under = (c: Cat, fit: string, all: string): string => [c.of ?? c.in, c.inside ? fit.replace('{n}', String(c.inside)) : c.where === 'post' || !c.n ? '' : all.replace('{n}', c.n > 999 ? `${(c.n / 1000).toFixed(1).replace('.0', '')}k` : String(c.n))].filter(Boolean).join(' · ');
