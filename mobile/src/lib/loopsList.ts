/** Spaces → Loops: the person's own Loops first, then the ones they joined (27 Dec: a member could reach a Loop only by its invite link). */
export const isJoined = (l: { ownerId?: string }, me: string | null | undefined): boolean => !!l.ownerId && !!me && l.ownerId !== me;
export const orderLoops = <T extends { ownerId?: string }>(loops: readonly T[], me: string | null | undefined): T[] => [...loops.filter(l => !isJoined(l, me)), ...loops.filter(l => isJoined(l, me))];
