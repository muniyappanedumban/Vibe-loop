/** Reaction numbers of a post as a person may see them. reactionsHidden comes from the server, which then sends no numbers at all;
 *  the app adds its own tap to them, so they are never shown. The author always sees their own. */
type P = { reactions?: Record<string, number> | null; reactionsHidden?: boolean };
export const reactionsShown = (p: P) => p.reactionsHidden !== true;
export const reactionTotal = (p: P): number | null => (reactionsShown(p) ? Object.values(p.reactions ?? {}).reduce((a, b) => a + (b || 0), 0) : null);
/** Text beside the heart: the number, or nothing at all (never "0" for something hidden). */
export const reactionText = (p: P, fmt: (n: number) => string): string => { const n = reactionTotal(p); return n === null ? '' : fmt(n); };
/** One reaction's number in the picker, or nothing. */
export const oneCount = (p: P, key: string): string => (reactionsShown(p) ? String(p.reactions?.[key] ?? 0) : '');
