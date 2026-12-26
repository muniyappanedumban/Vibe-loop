// Moving captions (captionStyles, OFF): one word at a time, karaoke, typed, or bouncing words, in time with the video. With reduced motion the words are marked but nothing jumps.
import React, { useEffect, useRef, useState } from 'react';
import { Animated, Easing, Text, View } from 'react-native';
import { t as $t } from '../lib/config';
import { useEngineRun } from '../lib/engineRun';
import { rowOf, typedAt, wordAt, wordsOf, type Moving } from '../lib/movingWords';
import { vfs } from '../theme/tokens';
export const moveName = (k: Moving) => k === 'word' ? $t('app.components.MovingWords.word', 'Word by word') : k === 'karaoke' ? $t('app.components.MovingWords.karaoke', 'Karaoke') : k === 'type' ? $t('app.components.MovingWords.type', 'Typewriter') : $t('app.components.MovingWords.bounce', 'Bounce');
const EDGE = { textShadowColor: '#1a0820', textShadowOffset: { width: 0, height: 1 }, textShadowRadius: 7 } as const;
const TINT = ['#fff', '#ffe04a'];
/** The player tells the time only now and then: between two times this goes on by itself, at most 0.7 s, so a stopped video stops the words too. */
function useSec(sec: number, on: boolean, every: number) {
  const base = useRef({ sec, at: Date.now() }); if (base.current.sec !== sec) base.current = { sec, at: Date.now() };
  const read = () => base.current.sec + Math.min(0.7, (Date.now() - base.current.at) / 1000); const [now, setNow] = useState(sec); const top = useRef(sec);
  useEffect(() => { if (!on) return; const h = setInterval(() => { const n = read(); top.current = n < top.current && top.current - n < 0.8 ? top.current : n; setNow(top.current); }, every); return () => clearInterval(h); }, [on, every]);   // eslint-disable-line react-hooks/exhaustive-deps
  return on ? Math.max(now, sec - 0.8) : sec;
}
function Leap({ on, kind, children }: { /** a new value starts it again */ on: number; kind: 'pop' | 'hop' | null; children: React.ReactNode }) {
  const v = useRef(new Animated.Value(1)).current;
  useEffect(() => { if (!kind) return; v.setValue(0); const a = Animated.timing(v, { toValue: 1, duration: kind === 'pop' ? 260 : 340, easing: kind === 'pop' ? Easing.out(Easing.back(2.2)) : Easing.linear, useNativeDriver: true }); a.start(); return () => { a.stop(); v.setValue(1); }; }, [on, kind, v]);
  return <Animated.View style={kind === 'pop' ? { transform: [{ scale: v.interpolate({ inputRange: [0, 1], outputRange: [0.7, 1] }) }] } : kind === 'hop' ? { transform: [{ translateY: v.interpolate({ inputRange: [0, 0.25, 0.5, 0.75, 1], outputRange: [0, -14, -20, -14, 0] }) }] } : null}>{children}</Animated.View>;
}
export function MovingWords({ text, kind, at, until, sec }: { text: string; kind: Moving; at: number; until: number; /** where the video is */ sec: number }) {
  const { still, gap } = useEngineRun('captionStyles'); const now = useSec(sec, until > at, gap(70)); const u = (now - at) / Math.max(0.3, until - at); const words = wordsOf(text); const { i } = wordAt(words, u);
  if (kind === 'type') { const s = typedAt(text, still ? 1 : u); return <View style={{ backgroundColor: 'rgba(20,8,30,.86)', borderRadius: 12, paddingHorizontal: 12, paddingVertical: 8 }}><Text style={{ color: '#7dffb8', fontSize: vfs(17), fontWeight: '600', lineHeight: vfs(23) }}>{s}<Text style={{ opacity: !still && Math.floor(now * 3) % 2 ? 0 : 1 }}>▎</Text></Text></View>; }
  if (kind === 'word') return <Leap on={i} kind={still ? null : 'pop'}><Text adjustsFontSizeToFit numberOfLines={1} style={[EDGE, { color: TINT[i % 2], fontSize: vfs(38), fontWeight: '900', textAlign: 'center' }]}>{words[i] ?? ''}</Text></Leap>;
  return <View style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'center', gap: kind === 'karaoke' ? 5 : 8 }}>{rowOf(words, i).map(({ w, n }) => { const on = n === i, said = n < i;
    return kind === 'karaoke' ? <View key={n} style={{ backgroundColor: on ? '#ff3d6e' : 'rgba(20,8,30,.72)', borderRadius: 9, paddingHorizontal: 8, paddingVertical: 4 }}><Text style={{ color: on || said ? '#fff' : 'rgba(255,255,255,.6)', fontSize: vfs(21), fontWeight: '800' }}>{w}</Text></View>
      : <Leap key={n} on={on ? 1 : 0} kind={on && !still ? 'hop' : null}><Text style={[EDGE, { color: on || said ? '#fff' : 'rgba(255,255,255,.6)', fontSize: vfs(23), fontWeight: '800' }]}>{w}</Text></Leap>; })}</View>;
}
