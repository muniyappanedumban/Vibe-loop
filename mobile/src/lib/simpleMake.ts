/** Simple LoopVib (features.simpleMode, OFF): what the + button offers and how the share page opens. Pure, tested in node. */
export type MakeKind = 'post' | 'story' | 'video' | 'live';
export type MakeStart = { screen: 'NewPost' | 'Live'; params?: { mode: 'post' | 'story'; pick: 'all' | 'videos' } };
const START: Record<MakeKind, MakeStart> = {
  post: { screen: 'NewPost', params: { mode: 'post', pick: 'all' } }, story: { screen: 'NewPost', params: { mode: 'story', pick: 'all' } },
  video: { screen: 'NewPost', params: { mode: 'post', pick: 'videos' } }, live: { screen: 'Live' },
};
export const startOf = (k: MakeKind): MakeStart => START[k];
export const simpleOn = (features: Record<string, unknown> | undefined): boolean => features?.simpleMode === true;
/** Live only where its screen is on: a choice that opens nothing is never offered. */
export const makeKinds = (screens: Record<string, boolean> | undefined): MakeKind[] => (screens?.Live === false ? ['post', 'story', 'video'] : ['post', 'story', 'video', 'live']);
/** The gallery opens by itself once, only on a page that came from + and has nothing in it yet (also no unfinished draft to offer). */
export const opensGallery = (p: { pick?: unknown; draftId?: unknown } | undefined, has: { media: number; text: string; offer: boolean }): 'all' | 'videos' | null =>
  (p?.pick === 'all' || p?.pick === 'videos') && !p.draftId && !has.media && !has.text.trim() && !has.offer ? p.pick : null;
