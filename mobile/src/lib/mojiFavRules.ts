// Favourite BubbleMojis (audit E/079, features.mojiFavs, OFF). Pure (test/mojiFavs.test.ts).
export const MAX_FAVS = 30; export const MOJIS = 1000;
export const cleanFavs = (v: unknown): number[] => [...new Set(Array.isArray(v) ? v.filter(x => Number.isInteger(x) && x >= 1 && x <= MOJIS) : [])].slice(0, MAX_FAVS);
/** Newest first. A full list keeps what it has: nothing the person chose drops out by itself. */
export const toggleMoji = (l: number[], id: number): number[] => (l.includes(id) ? l.filter(x => x !== id) : l.length >= MAX_FAVS ? l : [id, ...l]);
