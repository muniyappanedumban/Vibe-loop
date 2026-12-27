// Staff move the sections of a page and put their own between them (features.sectionsBuild, OFF; admin: App sections). Grows app-config `sections`:
// {screen: {id: {pos?: number, own?: {title, text, button?, page?}}}}. Pure (test/sectionsArrange.test.ts); components/OwnSections.tsx draws it.
import type { L } from './moduleRules';
export type Own = { title: L; text: L; button?: L; /** slug of a page made in Page Studio */ page?: string };
export type Entry = { shown?: boolean; pos?: number; own?: Own };
/** The sections of one page in the new order, among the places they had: what stands between them (a heading, a button) stays where it is. `at(x)` = the section's id, or null. */
export function arranged<T>(list: T[], at: (x: T) => string | null, cfg: Record<string, Entry> | undefined, make: (id: string, own: Own) => T): T[] {
  if (!cfg) return list; const places: number[] = []; list.forEach((x, i) => { if (at(x) !== null) places.push(i); }); if (!places.length) return list;
  const own = Object.entries(cfg).filter(([, e]) => e.own && e.shown !== false && typeof e.pos === 'number'); const moved = places.some(i => typeof cfg[at(list[i])!]?.pos === 'number'); if (!own.length && !moved) return list;
  const all = [...places.map((i, n) => ({ x: list[i], pos: cfg[at(list[i])!]?.pos ?? n + 1, n })), ...own.map(([id, e], n) => ({ x: make(id, e.own!), pos: e.pos!, n: 1000 + n }))].sort((a, b) => a.pos - b.pos || a.n - b.n).map(r => r.x);
  const last = places[places.length - 1], out: T[] = []; let k = 0;
  list.forEach((x, i) => { if (at(x) === null) out.push(x); else { out.push(all[k++]); if (i === last) while (k < all.length) out.push(all[k++]); } });      // more sections than places: the rest follows the last one
  return out;
}
