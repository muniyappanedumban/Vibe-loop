/** Which copy of a film opens: the one on the server, or changes that never reached it and wait on this phone. */
export type Kept = { id: string; body: any; base?: number; at: number };
export type Pick<D> = { use: 'server' | 'kept' | 'blank'; other?: D };
const same = (a: any, b: any) => JSON.stringify(a) === JSON.stringify(b);
/** `server` null: it has no such film. An older kept copy never replaces a newer film: both are offered. */
export function chooseFilm<D extends { version: number; body: any }>(server: D | null, kept: Kept | null, read: (b: any) => any = b => b): Pick<D> {
  if (!kept) return { use: server ? 'server' : 'blank' };
  if (!server) return { use: 'kept' };
  if (same(read(server.body), read(kept.body))) return { use: 'server' };
  return kept.base === server.version ? { use: 'kept' } : { use: 'kept', other: server };
}
export const filmKey = (who: string | null, id: string) => `vibeloop.film.${who}.${id}`;
export const filmsOf = (who: string | null, keys: readonly string[]) => keys.filter(k => k.startsWith(`vibeloop.film.${who}.`));
/** Films that are only on this phone so far, newest first. */
export const onlyHere = (kept: Kept[], onServer: { id: string }[] | null) => kept.filter(k => (k.body?.clips?.length ?? 0) > 0 && !onServer?.some(d => d.id === k.id)).sort((a, b) => b.at - a.at);
