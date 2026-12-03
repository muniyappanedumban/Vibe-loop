/** How wide a board may be: inside the screen's width and the height that is left, and never too small to play on. */
export const boardWidth = (screen: number, left: number, most: number, ratio: number) => Math.max(160, Math.min(screen - 32, most, Math.floor((left - 12) / ratio)));
