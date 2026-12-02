// ONE LIST 923 saved searches (server: routes_saved_search, features.savedSearches default OFF). Same normalising as the
// server (routes_search2.norm): lower case, single spaces, at most 60 characters. Pure, tested.
export const normSearch = (q: string) => (q ?? '').trim().toLowerCase().split(/\s+/).filter(Boolean).join(' ').slice(0, 60);
export const isSaved = (items: { q: string }[], q: string) => { const n = normSearch(q); return !!n && items.some(x => x.q === n); };
