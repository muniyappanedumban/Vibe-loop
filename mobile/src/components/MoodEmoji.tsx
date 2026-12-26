// LoopVib mood set on the phone (features.chatMoodSet, OFF): one drawn emoji from a token (":joy-mango-dots:", ":i_reply-ocean-waves:").
// The picture is lib/moodSet's own SVG (silhouette, base fill, pattern, radial glow, edge, then the face), parsed by react-native-svg once
// per token and kept: a grid of 168 cells reuses the parsed pictures, and each shade + pattern pair's pattern is built once (moodSet.pairDefs).
// A mood moves its own way (the prototype's keyframes, moodSet.moveOf) only where the caller's motion place allows it (lib/motion useMotion).
import React, { useEffect, useMemo, useRef } from 'react';
import { Animated, Easing, Platform, View, type StyleProp, type ViewStyle } from 'react-native';
import { SvgAst, parse } from 'react-native-svg';
import { useReduceMotion } from '../lib/motion';
import { moodSvg, moveOf, readToken, tokName } from '../lib/moodSet';

type Ast = ReturnType<typeof parse>;
const AST = new Map<string, Ast | null>();
/** The parsed picture of a token, kept (at most 600). null: not a valid token. */
export function moodAst(raw: string): Ast | null {
  let a = AST.get(raw);
  if (a === undefined) { const x = moodSvg(raw); try { a = x ? parse(x) : null; } catch { a = null; } if (AST.size > 600) AST.clear(); AST.set(raw, a); }
  return a;
}

/** Still picture. label: read out (a screen reader says "Sunny, mango dots"); hidden when the caller gives its own label. */
export const MoodEmoji = React.memo(function MoodEmoji({ tok, size = 24, label, hidden = false, style }: { tok: string; size?: number; label?: string; hidden?: boolean; style?: StyleProp<ViewStyle> }) {
  const ast = moodAst(tok); const t = readToken(tok);
  if (!ast || !t) return null;
  return <View style={[{ width: size, height: size }, style]} accessible={!hidden} importantForAccessibility={hidden ? 'no-hide-descendants' : 'auto'} accessibilityElementsHidden={hidden}
    accessibilityRole={hidden ? undefined : 'image'} accessibilityLabel={hidden ? undefined : label ?? tokName(t)}>
    <SvgAst ast={ast} override={{ width: size, height: size }} />
  </View>;
});

/** A mood that moves (big emoji alone in a message, the chat's header picture, the picker's preview). on: the caller's literal useMotion place.
 *  Loops a while, then rests (a long chat of big emoji does not run for ever); off or Reduce Motion: the still picture. */
export function MoodMoving({ tok, size, on: wanted, loops = 8, label, hidden }: { tok: string; size: number; on: boolean; loops?: number; label?: string; hidden?: boolean }) {
  const still = useReduceMotion(), on = wanted && !still;      // asks itself too: a caller that forgets never moves a picture for somebody who chose Less motion
  const t = readToken(tok); const mv = useMemo(() => (t && !t.icon ? moveOf(t.id) : null), [t?.id]);   // eslint-disable-line react-hooks/exhaustive-deps
  const v = useRef(new Animated.Value(0)).current;
  useEffect(() => {
    if (!on || !mv) { v.setValue(0); return; }
    const a = Animated.loop(Animated.timing(v, { toValue: 1, duration: mv.ms, easing: Easing.inOut(Easing.ease), useNativeDriver: Platform.OS !== 'web' }), { iterations: loops < 0 ? -1 : loops });
    v.setValue(0); a.start(); return () => a.stop();
  }, [on, mv, loops]);   // eslint-disable-line react-hooks/exhaustive-deps
  const pic = <MoodEmoji tok={tok} size={size} label={label} hidden={hidden} />;
  if (!on || !mv) return <Animated.View>{pic}</Animated.View>;      // same element type on and off: no remount when the switch changes
  const f = mv.frames; const inputRange = f.map(x => x.at); const lerp = (k: (x: typeof f[number]) => number) => v.interpolate({ inputRange, outputRange: f.map(k) });
  const transform: any[] = [...(mv.persp ? [{ perspective: mv.persp }] : []), { translateX: lerp(x => x.tx * size) }, { translateY: lerp(x => x.ty * size) },
    { rotate: v.interpolate({ inputRange, outputRange: f.map(x => `${x.rot}deg`) }) }, ...(f.some(x => x.rx) ? [{ rotateX: v.interpolate({ inputRange, outputRange: f.map(x => `${x.rx}deg`) }) }] : []),
    ...(f.some(x => x.skx) ? [{ skewX: v.interpolate({ inputRange, outputRange: f.map(x => `${x.skx}deg`) }) }] : []), { scaleX: lerp(x => x.sx) }, { scaleY: lerp(x => x.sy) }];
  return <Animated.View style={{ transform, opacity: f.some(x => x.op !== 1) ? lerp(x => x.op) : 1 }}>{pic}</Animated.View>;
}
