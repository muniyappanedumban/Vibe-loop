// Swipe down to close a full-screen page (simple mode). The page keeps its Close button; taps and sideways moves pass through.
import { useMemo, useRef } from 'react';
import { PanResponder } from 'react-native';
export const isPullDown = (dx: number, dy: number) => dy > 14 && dy > Math.abs(dx) * 1.5;
export const closes = (dy: number, vy: number) => dy > 110 || (dy > 50 && vy > 0.8);
export function usePullDown(on: boolean, close: () => void) {
  const cb = useRef(close); cb.current = close;
  const pan = useMemo(() => PanResponder.create({
    onMoveShouldSetPanResponder: (_, g) => on && isPullDown(g.dx, g.dy), onMoveShouldSetPanResponderCapture: (_, g) => on && isPullDown(g.dx, g.dy),
    onPanResponderRelease: (_, g) => { if (closes(g.dy, g.vy)) cb.current(); },
  }), [on]);
  return on ? pan.panHandlers : {};
}
