/** Comments over the page they belong to (features.commentSheet, OFF): the rules, without a screen, so they can be tested. */
/** With no page behind (opened from a link or a notification) there is nothing to lie over: the page of its own, as before. */
export const liesOver = (on: boolean, pageBehind: boolean) => on && pageBehind;
/** Never over the status bar and 40 of the post, and never behind the keyboard (`up`: how far it reaches). */
export const sheetHeight = (screen: number, top: number, up: number) => Math.round(Math.min(screen * 0.78, screen - top - 40 - up));
/** The finger moves down, not to the side: the sheet takes the touch. */
export const takesPull = (dx: number, dy: number) => dy > 8 && dy > Math.abs(dx);
/** Let go after a real pull, or a quick flick down: closed. */
export const pulledShut = (dy: number, vy: number) => dy > 60 || vy > 0.8;
