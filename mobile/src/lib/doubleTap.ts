// ONE LIST 1068 double tap to react (PostCard): two taps within DOUBLE_TAP_MS react with a heart (never un-react);
// a single tap opens the post after the window. Pure, tested.
export const DOUBLE_TAP_MS = 320;
export const isDoubleTap = (now: number, last: number) => last > 0 && now - last < DOUBLE_TAP_MS;
/** A double tap only ever adds the heart: it never removes or replaces a reaction the person already chose. */
export const doubleTapReacts = (mine: string | undefined) => mine == null;
