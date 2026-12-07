// Favourite shared themes (owner doc E/057), as plain rules. Only the code, name and side are kept; the theme itself is always read again
// from the server, so one that staff have hidden can't be used from here.
export type ThemeFav = { code: string; name: string; module: 'glow' | 'hush' };
export const MAX_FAVS = 30;
const ok = (f: any): f is ThemeFav => !!f && typeof f.code === 'string' && /^[A-Z0-9]{4,16}$/.test(f.code) && typeof f.name === 'string' && (f.module === 'glow' || f.module === 'hush');
export const cleanFavs = (v: unknown): ThemeFav[] => (Array.isArray(v) ? v.filter(ok).slice(0, MAX_FAVS).map(f => ({ code: f.code, name: f.name.slice(0, 40), module: f.module })) : []);
export const isFav = (l: readonly ThemeFav[], code: string) => l.some(f => f.code === code);
/** Newest first. Already there = taken out. A full list stays as it is (the screen says so). */
export const toggleFav = (l: ThemeFav[], f: ThemeFav): ThemeFav[] => (isFav(l, f.code) ? l.filter(x => x.code !== f.code) : l.length >= MAX_FAVS ? l : cleanFavs([f, ...l]));
export const keepOnly = <T>(by: Record<string, T[]>, ids: readonly string[]): Record<string, T[]> => Object.fromEntries(Object.entries(by).filter(([id]) => ids.includes(id)));
