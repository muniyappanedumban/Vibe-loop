// M23 (features.imageAlt, strict OFF): people's own descriptions of their pictures, for screen readers. Server: vibeloop2 1a0451b39.
// Kept by the picture's file, not its place in the tray: replacing a photo keeps the tray item, and an old description must not land on a new photo.
export const ALT_MAX = 200;
export type Alts = Record<string, string>;
type Item = { file: { uri: string; kind: string } };
export const altOf = (it: Item | undefined, alts: Alts) => (it && it.file.kind === 'image' ? (alts[it.file.uri] ?? '').trim() : '');
export const anyAlt = (items: Item[], alts: Alts) => items.some(i => !!altOf(i, alts));
/** New post: a description only where there is one. */
export const newMedia = (urls: string[], items: Item[], alts: Alts) => urls.map((url, i) => { const alt = altOf(items[i], alts); return alt ? { url, alt } : { url }; });
/** Edited post: only what the person changed is sent ("" takes one away); left out = the server keeps its own. So a post that was loaded
 *  while the switch was off, when the server sends no descriptions, can't wipe them. Switch off = nothing is sent. */
export const editedMedia = (urls: string[], items: Item[], alts: Alts, was: Alts, on: boolean) => urls.map((url, i) => { const alt = altOf(items[i], alts); return on && alt !== altOf(items[i], was) ? { url, alt } : { url }; });
/** The same picture under a new address (a magic filter) keeps its words. */
export const moved = (alts: Alts, was: string, now: string): Alts => (alts[was] ? { ...alts, [now]: alts[was] } : alts);
