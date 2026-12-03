import { PixelRatio } from 'react-native';
/** The height of a box with one line of text: as drawn at the normal text size, taller when the phone's text is larger, so nothing is cut off. most: how far the text in it may grow. */
export const tall = (h: number, most = 2): number => Math.round(h * Math.min(most, Math.max(1, PixelRatio.getFontScale() || 1)));
