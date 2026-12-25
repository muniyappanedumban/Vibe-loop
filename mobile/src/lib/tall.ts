import { PixelRatio } from 'react-native';
/** The height of a box with one line of text: as drawn at the normal text size, taller when the phone's text is larger, so nothing is cut off. most: how far the text in it may grow. */
export const tall = (h: number, most = 2): number => Math.round(h * Math.min(most, Math.max(1, PixelRatio.getFontScale() || 1)));
/** A name of one or two lines on cards that stand side by side: it always takes the room of two, so the prices under it are on one line. size: how large its letters are. */
export const twoLines = (size: number) => ({ lineHeight: Math.round(size * 1.35), minHeight: tall(2 * Math.round(size * 1.35)) });
