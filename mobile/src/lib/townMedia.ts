/** L120 Town detail (features.townMedia, OFF): pure rules for the Hood's cover picture and media tab. The server checks everything again. */
export type TownMediaItem = { id: string; kind: 'image' | 'video' | string; url: string; caption: string; at: number; mine: boolean };
/** Next page: newest first, appended without repeats. */
export const mergeMedia = (have: TownMediaItem[], page: TownMediaItem[]) => { const seen = new Set(have.map(x => x.id)); return [...have, ...page.filter(x => !seen.has(x.id))]; };
export const canSetCover = (role: string | null | undefined) => role === 'owner' || role === 'admin';
export const canRemoveMedia = (it: { mine: boolean }, canRemoveAny: boolean) => it.mine || canRemoveAny;
export const isShareableMedia = (kind: string) => kind === 'image' || kind === 'video';
