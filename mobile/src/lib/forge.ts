// R167-06 VibeForge (features.vibeForge, strict OFF): pure helpers for the team screen.
export const forgeOn = (features: unknown) => (features as Record<string, unknown>)?.vibeForge === true;
export type Editor = { userId: string; handle: string; name: string; status: 'invited' | 'accepted' | 'declined' };
/** What the viewer may do on the team screen. */
export function forgeActions(me: string, author: string, editors: Editor[]) {
  const mine = editors.find(e => e.userId === me);
  return { canInvite: me === author, canAccept: mine?.status === 'invited', canLeave: !!mine && mine.status !== 'declined' && me !== author,
    canRemove: (e: Editor) => me === author && e.status !== 'declined' };
}
export const cleanHandle = (s: string) => s.trim().replace(/^@+/, '').toLowerCase();
