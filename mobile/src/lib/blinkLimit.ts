// A Story's photo or video that each person can open only 1, 3 or 5 times, shown for some seconds (features.blinkLimits, OFF; server blink_limits.py). Pure (test/blinkLimit.test.ts).
export const LOOKS = [1, 3, 5] as const;
export const SECONDS = [3, 5, 10] as const;
export type Lim = { views: number; showSec: number };
/** What a saved draft said, or null when it isn't one of the choices. */
export const limOf = (v: any): Lim | null => (v && LOOKS.includes(v.views) && SECONDS.includes(v.showSec) ? { views: v.views, showSec: v.showSec } : null);
/** The fields to post. `can`: there is a photo or video and no chain. A choice that can't be kept sends nothing here, and the screen hides it. */
export const limBody = (l: Lim | null, can: boolean): Partial<Lim> => (l && can ? { views: l.views, showSec: l.showSec } : {});
/** The viewer's side: the story is closed until it is opened. The author sees their own as always. */
export const closedFor = (sp: any, mine: boolean): { left: number; sec: number } | null => (!mine && sp?.limit ? { left: Math.max(0, Number(sp.limit.left) || 0), sec: Number(sp.limit.sec) || 10 } : null);
