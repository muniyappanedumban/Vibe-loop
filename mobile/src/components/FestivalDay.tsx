// The festival of the day on the two homes (features.festivalLooks, OFF): one greeting line in the state's own language, and once a day a light fall of petals or stars that ends by itself.
// Never over typing, a call, payments or safety pages. A day of mourning keeps the original look: nothing of this is there. FestMark is the small drawing of empty lists: petals and rings of this festival's own count.
import React, { useEffect, useState } from 'react';
import { Animated, Image, Keyboard, Platform, Pressable, StyleSheet, Text, View } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import Svg, { Circle, Ellipse } from 'react-native-svg';
import { t as $t, useConfig } from '../lib/config';
import { lowEndNow } from '../lib/deviceClass';
import { goTo, quiet } from '../lib/guard';
import { useLetters } from '../lib/videoLook';
import { readBattery } from '../lib/lowBattery';
import { useStillFor } from '../lib/motion';
import { PLAIN } from '../lib/quietRules';
import type { ThemeKey } from '../lib/layers';
import { CC } from '../chat/theme';
import { fallKey, festivalOf, mayFall, type Festival } from '../theme/festivalLook';
import { festPic, wornFestival } from '../theme/festivalWear';
import { isDark } from '../theme/appearance';
import { C, S, T } from '../theme/tokens';
import { Icon } from './Icon';
import { FALL_MS, Theme } from './Theme';
const K = 'app.components.FestivalDay.', SEEN = 'vl.festival.seen';
export const useFestival = (): Festival | null => useConfig(s => festivalOf(s.cfg));

/** The festival's own small pattern. On pages about money, safety or sign-in, and on any other day: what was there before. */
export function FestMark({ size = 44, children }: { size?: number; children: React.ReactNode }) {
  const f = useFestival(); return f && !quiet() ? <FestArt f={f} size={size} /> : <>{children}</>;
}
export function FestArt({ f, size = 44 }: { f: Pick<Festival, 'colors' | 'pat'>; size?: number }) {
  const [n = 8, rings = 2, turn = 0] = f.pat ?? [], count = Math.max(4, Math.min(24, n)), rows = Math.max(1, Math.min(4, rings));
  return <View accessible={false} importantForAccessibility="no-hide-descendants"><Svg width={size} height={size} viewBox="0 0 100 100"><Circle cx={50} cy={50} r={49} fill={f.colors[2] ?? '#FFF6E8'} />
    {Array.from({ length: rows }, (_, r) => { const out = 42 - r * (34 / rows); return Array.from({ length: count }, (_x, i) => <Ellipse key={`${r}-${i}`} cx={50} cy={50 - out + 8} rx={Math.max(1.6, (out * 2.1) / count)} ry={9 - r} fill={f.colors[r % 2]} opacity={r ? 0.85 : 1} transform={`rotate(${(360 / count) * (i + (r % 2 ? 0.5 : 0)) + turn} 50 50)`} />); })}
    <Circle cx={50} cy={50} r={6} fill={f.colors[2] ?? f.colors[1]} stroke={f.colors[0]} strokeWidth={2} /></Svg></View>;
}
/** The scene of a festival as a still picture; while it is not here yet, or could not come: nothing. */
export function FestPic({ pic, style }: { pic?: string; style?: any }) {
  const [bad, setBad] = useState(''); return pic && bad !== pic ? <Image source={{ uri: festPic(pic) }} style={style} resizeMode="cover" fadeDuration={0} onError={() => setBad(pic)} accessible={false} accessibilityIgnoresInvertColors /> : null;
}
/** A small thing of the festival drawn in 3D (a pot, a lamp, a drum, a kite, a star, a basket); children: what stands there without one. */
export function FestThing({ f, n = 0, size, children = null }: { f: Pick<Festival, 'things'>; n?: number; size: number; children?: React.ReactNode }) {
  const p = Array.isArray(f.things) ? f.things[n] : undefined, [bad, setBad] = useState(''); return typeof p === 'string' && bad !== p ? <Image source={{ uri: festPic(p) }} style={{ width: size, height: size }} resizeMode="contain" fadeDuration={0} onError={() => setBad(p)} accessible={false} accessibilityIgnoresInvertColors /> : <>{children}</>;
}
/** The scene, very light, behind a page: so light that every word stays readable (backend test: .10 at night, .08 by day). It drifts once when the page opens, then stands still. Not on weak phones, and not on pages about money or safety. */
export function FestBack({ side, page }: { side: 'glow' | 'hush'; page?: string }) {
  const f = useFestival(), worn = f && wornFestival(side)?.id === f.id && !PLAIN.has((page ?? '').split('-')[0]) && !!f.pic && !lowEndNow(useConfig.getState().cfg), still = useStillFor('both.festival_theme_fall') || !f?.fall, [go] = useState(() => new Animated.Value(0));
  useEffect(() => { if (!worn || still) return; const a = Animated.timing(go, { toValue: 1, duration: FALL_MS, useNativeDriver: true }); a.start(); return () => a.stop(); }, [worn, still, go]);
  return worn ? <Animated.View pointerEvents="none" importantForAccessibility="no-hide-descendants" accessibilityElementsHidden style={[StyleSheet.absoluteFill, { overflow: 'hidden', opacity: isDark(side === 'hush' ? 'chat' : 'social') ? 0.1 : 0.08, transform: [{ scale: still ? 1 : go.interpolate({ inputRange: [0, 1], outputRange: [1.08, 1] }) }] }]}><FestPic pic={f!.pic} style={{ width: '100%', height: '100%' }} /></Animated.View> : null;
}
/** The opening page and the first pages before sign-in: the scene of the festival kept on this phone, standing still, with a shade for the words over it. */
export function FestOpen({ words }: { words?: boolean }) {
  const f = wornFestival(), type = useLetters(words ? f?.type : undefined, f?.own ?? f?.greet ?? ''); if (!f?.pic) return null;
  return <View pointerEvents="none" style={StyleSheet.absoluteFill}><FestPic pic={f.pic} style={{ width: '100%', height: '100%' }} /><View style={[StyleSheet.absoluteFill, { backgroundColor: 'rgba(8,8,20,0.5)' }]} />
    {[0, 1].map(n => <View key={n} style={{ position: 'absolute', bottom: words ? 132 : 12, [n ? 'right' : 'left']: 20, opacity: words ? 1 : 0.55 }}><FestThing f={f} n={n} size={words ? 96 : 60} /></View>)}
    {words ? <Text style={{ position: 'absolute', left: 24, right: 24, bottom: 72, textAlign: 'center', color: '#fff', fontSize: 20, fontWeight: '700', ...type }}>{f.own ?? f.greet}</Text> : null}</View>;
}
/** While a list loads: the festival's small drawing above the usual sign, standing still (festivalMotion). Not with less motion, and not on pages about money or safety: there nothing of a festival is worn. */
export function FestLoad({ children }: { children: React.ReactNode }) {
  const f = useFestival(), still = useStillFor('both.festival_theme_fall'); return f?.move && !still && wornFestival()?.id === f.id && !quiet() ? <View><View style={{ alignItems: 'center', paddingVertical: S.sm }}><FestArt f={f} size={40} /></View>{children}</View> : <>{children}</>;
}
const RAJI_SEEN = 'vl.festival.raji';
/** RAJI's own first line on the day: the greeting our team approved, once a day (festivalRaji; the person's own switch is on the festival page). */
export function RajiFestLine() {
  const f = useFestival(), [on, setOn] = useState(false), type = useLetters(f?.raji ? f.type : undefined, f?.own ?? f?.greet ?? ''), key = f?.raji ? fallKey(f) : '';
  useEffect(() => { if (!key) { setOn(false); return; } let live = true; AsyncStorage.getItem(RAJI_SEEN).then(seen => { if (!live || seen === key) return; setOn(true); void AsyncStorage.setItem(RAJI_SEEN, key).catch(() => {}); }).catch(() => {}); return () => { live = false; }; }, [key]);
  return f && on ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, marginBottom: S.md, padding: S.md, borderRadius: 16, backgroundColor: C.surface }}><FestArt f={f} size={30} /><View style={{ flex: 1, minWidth: 0 }}><Text style={[T.body, { fontWeight: '700' }, type]}>{f.own ?? f.greet}</Text>{f.own ? <Text style={T.small}>{f.greet}</Text> : null}</View></View> : null;
}
/** One soft fall, once a day, then gone. */
function Fall({ f }: { f: Festival }) {
  const still = useStillFor('both.festival_theme_fall'), [on, setOn] = useState(false);
  useEffect(() => { let live = true, off: ReturnType<typeof setTimeout> | undefined; Promise.all([AsyncStorage.getItem(SEEN), readBattery(Number(useConfig.getState().cfg?.limits?.lowBatteryPct) || 20)]).then(([seen, low]) => {
    if (!live || !mayFall(f, { seen, still, low, weak: lowEndNow(useConfig.getState().cfg), quiet: quiet() || Keyboard.isVisible?.() === true })) return;
    AsyncStorage.setItem(SEEN, fallKey(f)).catch(() => {}); setOn(true); off = setTimeout(() => setOn(false), FALL_MS);
  }).catch(() => {}); return () => { live = false; if (off) clearTimeout(off); }; }, [f.id, still]);
  return on && !still ? <View pointerEvents="none" style={{ position: 'absolute', top: -80, left: 0, right: 0, height: 380, zIndex: 5 }}><Theme theme={f.fall as ThemeKey} /></View> : null;
}
export function FestivalDay({ side }: { side: 'glow' | 'hush' }) {
  const f = useFestival(), type = useLetters(f?.type, f?.own ?? f?.greet ?? ''); if (!f) return null;
  const P = side === 'hush' ? CC : C, first = f.own ?? f.greet;
  return <View style={{ marginBottom: S.sm, zIndex: 1 }}>
    <Pressable onPress={() => goTo('FestivalDays')} accessibilityRole="button" accessibilityLabel={`${first}. ${f.name}`} accessibilityHint={$t(K + 'hint', 'Opens the coming festivals')} style={{ minHeight: 44, flexDirection: 'row', alignItems: 'center', gap: S.sm, paddingHorizontal: S.md, paddingVertical: 6, borderRadius: 14, backgroundColor: P.surface, borderWidth: Platform.OS === 'web' ? 1 : 0.5, borderColor: P.line }}>
      <FestThing f={f} size={36}><FestArt f={f} size={30} /></FestThing>
      <View style={{ flex: 1, minWidth: 0 }}><Text style={[T.body, { color: P.ink, fontWeight: '700' }, type]}>{first}</Text>{f.own || f.part || first !== f.name ? <Text style={[T.tiny, { color: P.inkSoft }]}>{f.part ? `${f.name} · ${f.part}` : f.name}</Text> : null}</View>
      <Icon name="chevron" size={16} color={P.inkSoft} />
    </Pressable>
    <Fall f={f} />
  </View>;
}
