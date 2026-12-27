import { useSafeAreaInsets } from 'react-native-safe-area-context';
/** Room under a bar or sheet that stands at the bottom: the design's own gap, or more where the phone's own keys or line lie there (three-key phones: 48). */
export const lowEdge = (gap: number, inset: number) => Math.max(gap, (Number.isFinite(inset) ? inset : 0) + 8);
export const useLowEdge = (gap: number) => lowEdge(gap, useSafeAreaInsets().bottom);
