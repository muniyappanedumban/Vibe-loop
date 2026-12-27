// The sealed capsule of features.capsuleGather (OFF): it shakes when somebody arrives, and its two halves part when it opens.
import React, { useEffect, useRef } from 'react';
import { useArtId } from '../../lib/artId';
import { Animated, Easing, Text, View } from 'react-native';
import Svg, { Defs, LinearGradient, Path, Rect, Stop } from 'react-native-svg';
import { t as $t } from '../../lib/config';
import { useEngineRun } from '../../lib/engineRun';
import { Avatar } from '../UI';
import { Icon } from '../Icon';
import { S, T } from '../../theme/tokens';
import { DUR } from '../../theme/motionTokens';
const K = 'app.components.engines.CapsuleShell.';
const Half = ({ top }: { top: boolean }) => { const id = useArtId('cap'); return <Svg width={104} height={100} viewBox="0 0 104 100"><Defs><LinearGradient id={id} x1="0" y1="0" x2="0" y2="1"><Stop offset="0" stopColor={top ? '#FFE08A' : '#FF6B57'} /><Stop offset="1" stopColor={top ? '#FF9D4D' : '#B3264A'} /></LinearGradient></Defs>
  <Path d={top ? 'M0 100V52A52 52 0 0 1 104 52V100Z' : 'M0 0V48A52 52 0 0 0 104 48V0Z'} fill={`url(#${id})`} /><Rect x={12} y={top ? 26 : 10} width={12} height={58} rx={6} fill="rgba(255,255,255,.35)" /></Svg>; };
export function CapsuleShell({ open, here, children }: { open: boolean; /** how many are there now */ here: number; /** what is inside */ children?: React.ReactNode }) {
  const { still } = useEngineRun('capsuleGather'); const u = useRef(new Animated.Value(open ? 1 : 0)).current, shake = useRef(new Animated.Value(0)).current; const n = useRef(here);
  useEffect(() => { if (still) { u.setValue(open ? 1 : 0); return; } const a = Animated.timing(u, { toValue: open ? 1 : 0, duration: DUR.long, easing: Easing.inOut(Easing.cubic), useNativeDriver: true }); a.start(); return () => a.stop(); }, [open, still, u]);
  useEffect(() => { if (here > n.current && !still) Animated.sequence([1, -1, 0.6, -0.6, 0].map(v => Animated.timing(shake, { toValue: v, duration: DUR.tick, useNativeDriver: true }))).start(); n.current = here; }, [here, still, shake]);
  const half = (top: boolean) => <Animated.View pointerEvents="none" style={{ position: 'absolute', alignSelf: 'center', top: top ? 10 : 110, opacity: u.interpolate({ inputRange: [0, 0.5, 1], outputRange: [1, 0.8, 0] }), transform: [{ translateX: shake.interpolate({ inputRange: [-1, 1], outputRange: [-6, 6] }) }, { translateY: u.interpolate({ inputRange: [0, 1], outputRange: [0, top ? -110 : 110] }) }, { rotate: u.interpolate({ inputRange: [0, 1], outputRange: ['0deg', top ? '-24deg' : '24deg'] }) }] }}><Half top={top} /></Animated.View>;
  return <View style={open ? { overflow: 'hidden', borderRadius: 18 } : { height: 220, overflow: 'hidden', borderRadius: 18, backgroundColor: '#14506A' }}>{open ? <Animated.View style={{ transform: [{ scale: u.interpolate({ inputRange: [0, 1], outputRange: [0.5, 1] }) }] }}>{children}</Animated.View> : null}{half(true)}{half(false)}
    {!open ? <View pointerEvents="none" style={{ position: 'absolute', alignSelf: 'center', top: 88, width: 44, height: 44, borderRadius: 22, backgroundColor: '#FFE08A', borderWidth: 4, borderColor: '#1A1424', alignItems: 'center', justifyContent: 'center' }}><Icon name="lock" size={20} color="#1A1424" /></View> : null}</View>;
}
/** A place for each friend that is needed; it fills when somebody is there. */
export function Gathering({ people, need }: { people: { user: { id: string; name: string; hue?: number } | null; in: boolean; here: boolean }[]; need: number }) {
  const here = people.filter(p => p.here && p.user); return <View accessible accessibilityLiveRegion="polite" accessibilityLabel={$t(K + 'there', '{a} of {b} are there').replace('{a}', String(here.length)).replace('{b}', String(need))} style={{ alignItems: 'center', gap: S.sm }}><View style={{ flexDirection: 'row', gap: 8 }}>{Array.from({ length: Math.max(need, here.length) }, (_, i) => here[i]?.user ? <Avatar key={i} name={here[i].user!.name} hue={here[i].user!.hue ?? 230} size={36} /> : <View key={i} style={{ width: 36, height: 36, borderRadius: 18, borderWidth: 2, borderStyle: 'dashed', borderColor: '#8A86A0' }} />)}</View>
    <Text style={T.small}>{$t(K + 'there', '{a} of {b} are there').replace('{a}', String(here.length)).replace('{b}', String(need))}</Text></View>;
}
