/** Simple LoopVib: where each tool is offered. Pure rules for the admin page (the server checks the same). */
export type Place = 'home' | 'tools' | 'hidden';
export type PlaceItem = { id: string; name: string; route: string; needs: string | null; place: Place; on: boolean };
export const PLACES: [Place, string][] = [['home', 'Home'], ['tools', 'Tools'], ['hidden', 'Not listed']];
export const placesOf = (items: PlaceItem[]): Record<string, Place> => Object.fromEntries(items.map(i => [i.id, i.place]));
/** Home holds one item: choosing Home for one moves the item that was there to Tools. */
export function choose(now: Record<string, Place>, id: string, place: Place): Record<string, Place> {
  const next = { ...now, [id]: place };
  if (place === 'home') for (const k of Object.keys(next)) if (k !== id && next[k] === 'home') next[k] = 'tools';
  return next;
}
export const changed = (was: Record<string, Place>, now: Record<string, Place>) => Object.keys(now).filter(k => now[k] !== was[k]);
/** What a person sees, read from the choices on the page: an item whose switch is off is left out wherever it is placed. */
export function preview(items: PlaceItem[], now: Record<string, Place>): { home: string | null; tools: string[] } {
  const ok = items.filter(i => i.on);
  return { home: ok.find(i => now[i.id] === 'home')?.name ?? null, tools: ok.filter(i => now[i.id] === 'tools').map(i => i.name) };
}
export const reasonOk = (v: string | null) => !!v && v.trim().length >= 5 && v.trim().length <= 300;
