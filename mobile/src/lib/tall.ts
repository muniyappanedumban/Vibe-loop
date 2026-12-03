import { PixelRatio } from 'react-native';
/** The height of a box with one line of text: as drawn at the normal text size, taller when the phone's text is larger, so nothing is cut off. */
export const tall = (h: number): number => Math.round(h * Math.min(2, Math.max(1, PixelRatio.getFontScale() || 1)));
