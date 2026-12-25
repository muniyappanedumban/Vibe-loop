// The running line at the top of a Story. It keeps the time by itself: the page around it (picture, words, reactions, comments) is not drawn again ten
// times a second, and the line glides instead of stepping (with Reduce Motion it steps). It waits while the Story is not in front: a page was opened from it, or the app is away.
// The page hears one thing: the end.
import React, { useEffect, useRef, useState } from 'react';
import { Animated, AppState, Easing, type StyleProp, type ViewStyle } from 'react-native';
import { useIsFocused } from '@react-navigation/native';
import { TICK_MS, tick } from '../lib/storyTime';
import { useReduceMotion } from '../lib/motion';

export function StoryLine({ id, runs, part, onEnd, full, style }: {
  /** the line starts again when this changes */ id: string | number;
  /** false while the person holds, types or has a sheet open: the line waits where it is */ runs: boolean;
  /** how much passes in a tenth of a second; asked each time, as the length of a video is known only once it has loaded */ part: () => number;
  onEnd: () => void;
  /** the whole line, standing still (a video that shows its own time, or a Story that has run) */ full?: boolean;
  style: StyleProp<ViewStyle>;
}) {
  const front = useIsFocused(), still = useReduceMotion(); const [awake, setAwake] = useState(true);
  const at = useRef(0), x = useRef(new Animated.Value(0)).current, page = useRef({ part, onEnd }); page.current = { part, onEnd };
  useEffect(() => { const s = AppState.addEventListener('change', now => setAwake(now === 'active')); return () => s.remove(); }, []);
  useEffect(() => { at.current = full ? 1 : 0; x.stopAnimation(); x.setValue(at.current); }, [id, full, x]);
  const go = runs && front && awake && !full;
  useEffect(() => {
    if (!go) return;
    const t = setInterval(() => {
      const n = tick(at.current, page.current.part()); if (n.at === at.current) return; at.current = n.at;
      if (still) x.setValue(n.at); else Animated.timing(x, { toValue: n.at, duration: TICK_MS, easing: Easing.linear, useNativeDriver: true }).start();
      if (n.ended) page.current.onEnd();
    }, TICK_MS);
    return () => clearInterval(t);
  }, [go, id, x, still]);
  return <Animated.View style={[style, { width: '100%', transformOrigin: 'left', transform: [{ scaleX: x }] }]} />;
}
