// Our own windows (the phone's permission question, photo picker, share sheet) put the app behind them for a moment. That is not the person leaving,
// so the Hush cover stays away for it. Only the very next step back counts, and only right after we opened something: Home or another app is always covered.
const SOON = 1500;
let at = 0;
export const opening = (now = Date.now()): void => { at = now; };
/** Asked once when the app goes behind something: was that us? */
export const ours = (now = Date.now()): boolean => { const yes = at > 0 && now - at >= 0 && now - at <= SOON; at = 0; return yes; };
