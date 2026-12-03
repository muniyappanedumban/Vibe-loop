// M23 (features.imageAlt, strict OFF): people's own descriptions of their pictures, for screen readers. Server: vibeloop2 1a0451b39.
// Kept by the picture's file, not its place in the tray: replacing a photo keeps the tray item, and an old description must not land on a new photo.
export const ALT_MAX = 200;
export type Alts = Record<string, string>;
type Item = { file: { uri: string; kind: string } };
export const altOf = (it: Item | undefined, alts: Alts) => (it && it.file.kind === 'image' ? (alts[it.file.uri] ?? '').trim() : '');
export const anyAlt = (items: Item[], alts: Alts) => items.some(i => !!altOf(i, alts));
/** New post: a description only where there is one. */
export const newMedia = (urls: string[], items: Item[], alts: Alts) => urls.map((url, i) => { const alt = altOf(items[i], alts); return alt ? { url, alt } : { url }; });
/** Edited post: every picture says its description, because "" is how one is taken away (left out = the server keeps the old one). Switch off = nothing is said. */
export const editedMedia = (urls: string[], items: Item[], alts: Alts, on: boolean) => urls.map((url, i) => (on && items[i]?.file.kind === 'image' ? { url, alt: altOf(items[i], alts) } : { url }));
