// The board of a game with buttons takes the height that is left, so that the buttons under it are always on the screen.
import { useState } from 'react';
import { useWindowDimensions, type LayoutChangeEvent } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { boardWidth } from './boardFit';

/** Give `top` to the View around the game, `board` to the board and `under` to the View with everything below it (as onLayout). */
export function useBoard(most: number, ratio: number) {
  const { width, height } = useWindowDimensions(), ins = useSafeAreaInsets(); const [at, setAt] = useState({ top: 0, board: 0, under: 0 });
  const put = (k: 'top' | 'board' | 'under', v: number) => setAt(a => (k === 'under' ? v <= a.under : Math.abs(v - a[k]) < 1) ? a : { ...a, [k]: v });   // the tallest set of buttons counts: the board doesn't jump between serve and rally
  const W = boardWidth(width, height - ins.bottom - at.top - at.board - at.under, most, ratio);
  return { W, H: W * ratio, top: (e: LayoutChangeEvent) => put('top', e.nativeEvent.layout.y), board: (e: LayoutChangeEvent) => put('board', e.nativeEvent.layout.y), under: (e: LayoutChangeEvent) => put('under', e.nativeEvent.layout.height) };
}
