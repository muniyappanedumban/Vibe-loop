/** Back-to-top appears after this many points of scrolling (pure; tested). */
export const TOP_BUTTON_AFTER = 600;
export const showTopButton = (y: number) => y > TOP_BUTTON_AFTER;
