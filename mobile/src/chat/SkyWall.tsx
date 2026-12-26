// Living theme (features.skyTheme, OFF): a chat background whose sky follows the clock of this phone. Only I see it, like every other wallpaper.
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Animated, Easing, Pressable, StyleSheet, Text, View } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import Svg, { Circle, Path } from 'react-native-svg';
import { t as $t, useConfig, useSwitch } from '../lib/config';
import { chance } from '../lib/crumbs';
import { batteryLow } from '../lib/lowBattery';
import { useStillFor } from '../lib/motion';
import { useScreenFocused } from '../lib/oneSound';
import { LANDS, hourNow, landOf, landShapes, skyAt, type Land } from '../lib/sky';
import { useEngineValues } from '../lib/socialEngines';
import { SlideBar } from '../components/SlideBar';
import { S } from '../theme/tokens';
import { CC } from './theme';
import { ct } from './ui';
import type { Conv } from './useChat';
const K = 'app.chat.SkyWall.';

/** One cloud that crosses slowly; it stands still on a low battery, with less motion and when the chat is not in front. */
function Cloud({ n, day, move }: { n: number; day: number; move: boolean }) {
  const x = useRef(new Animated.Value(chance(n, 4))).current; const from = useRef(chance(n, 4));
  useEffect(() => { if (!move) return; const lap = 90_000 + n * 40_000; let live = true; const go = (a: number) => { x.setValue(a); Animated.timing(x, { toValue: 1, duration: lap * (1 - a), easing: Easing.linear, useNativeDriver: true }).start(({ finished }) => { if (finished && live) go(0); }); }; go(from.current); return () => { live = false; x.stopAnimation(v => { from.current = v; }); }; }, [move]);
  const c = `rgba(255,255,255,${0.12 + day * 0.5})`; const ball = (l: number, t: number, r: number) => <View style={{ position: 'absolute', left: l, top: t, width: r, height: r, borderRadius: r / 2, backgroundColor: c }} />;
  return <Animated.View style={{ position: 'absolute', top: `${[16, 58, 52][n]}%`, left: 0, transform: [{ translateX: x.interpolate({ inputRange: [0, 1], outputRange: [-90, 460] }) }] }}><View style={{ width: 84, height: 44, opacity: 0.9 }}>{ball(0, 14, 28)}{ball(20, 2, 38)}{ball(50, 14, 30)}</View></Animated.View>;
}

export const SkyWall = React.memo(function SkyWall({ land, hour, small }: { land: Land; /** a preview at this hour; else now */ hour?: number; small?: boolean }) {
  const [now, setNow] = useState(hourNow); const here = useScreenFocused(), still = useStillFor('glow.filter_swipe'); useEffect(() => { if (hour !== undefined || !here) return; setNow(hourNow()); const t = setInterval(() => setNow(hourNow()), 60_000); return () => clearInterval(t); }, [hour, here]);
  const at = Math.round((hour ?? now) * 12) / 12; const sky = useMemo(() => skyAt(at), [at]), shapes = useMemo(() => landShapes(land, sky), [land, sky]); const night = 1 - sky.day;
  return <View pointerEvents="none" style={[StyleSheet.absoluteFill, { overflow: 'hidden' }]} accessibilityElementsHidden importantForAccessibility="no-hide-descendants">
    <LinearGradient colors={sky.colors} locations={[0, 0.45, 0.8]} style={StyleSheet.absoluteFill} />
    <Svg width="100%" height="100%" viewBox="0 0 220 390" preserveAspectRatio="xMidYMax slice" style={StyleSheet.absoluteFill}>
      {night > 0.05 ? Array.from({ length: small ? 18 : 60 }, (_, k) => <Circle key={k} cx={chance(k, 1) * 220} cy={chance(k, 2) * 230} r={0.3 + chance(k, 3) * 1.2} fill="#fff" opacity={night * (0.45 + chance(k, 6) * 0.5)} />) : null}
      {sky.sun ? <><Circle cx={sky.sun.x} cy={sky.sun.y} r={34} fill="rgba(255,244,200,.22)" /><Circle cx={sky.sun.x} cy={sky.sun.y} r={22} fill={sky.sun.high > 0.4 ? '#FFF0BE' : '#FFC27A'} /></> : null}
      {sky.moon ? <><Circle cx={sky.moon.x} cy={sky.moon.y} r={17} fill="#F3F0FF" /><Circle cx={sky.moon.x - 5} cy={sky.moon.y - 3} r={3.5} fill="#D6D0EE" /><Circle cx={sky.moon.x + 6} cy={sky.moon.y + 5} r={2.5} fill="#D6D0EE" /></> : null}
    </Svg>
    {small ? null : [0, 1, 2].map(n => <Cloud key={n} n={n} day={sky.day} move={here && !still && !batteryLow()} />)}
    <Svg width="100%" height="100%" viewBox="0 0 220 390" preserveAspectRatio="xMidYMax slice" style={StyleSheet.absoluteFill}>{shapes.map((s, i) => <Path key={i} d={s.d} fill={s.f} />)}</Svg>
  </View>;
});

/** What a chat with this background needs: the land, how clear the bubbles are, and a ground for the words outside them. null: another wallpaper, or switched off. */
export function useSky(value?: string | null): { land: Land; glass: number; word: object } | null {
  const on = useSwitch('skyTheme'), walls = useConfig(s => s.cfg.appearance?.wallpapers?.enabled === true); const { skyGlass } = useEngineValues('skyTheme'); const land = on && walls ? landOf(value) : null;
  return useMemo(() => (land ? { land, glass: skyGlass, word: { color: '#1A1424', backgroundColor: 'rgba(255,255,255,.74)', borderRadius: 8, paddingHorizontal: 6, overflow: 'hidden' } } : null), [land, skyGlass]);
}

/** In a chat's settings, under the wallpapers. */
export function SkyPick({ c, patch }: { c: Conv; patch: (b: any, ok?: string) => Promise<any> }) {
  const on = useSwitch('skyTheme'), walls = useConfig(s => s.cfg.appearance?.wallpapers?.enabled === true); const [hour, setHour] = useState(() => Math.round(hourNow() * 2) / 2); const [touched, setTouched] = useState(false); if (!on || !walls) return null;
  const names: Record<Land, string> = { Hills: $t(K + 'hills', 'Hills'), Sea: $t(K + 'sea', 'Sea'), City: $t(K + 'city', 'City') }; const cur = landOf(c.wallpaper);
  return <View style={{ marginTop: S.sm, gap: 6 }}><Text style={ct.tiny}>{$t(K + 'title', 'A SKY THAT FOLLOWS THE TIME OF DAY')}</Text>
    <View style={{ flexDirection: 'row', gap: S.sm }}>{LANDS.map(l => <Pressable key={l} accessibilityRole="button" accessibilityState={{ selected: cur === l }} accessibilityLabel={names[l]} onPress={() => patch({ wallpaper: cur === l ? 'none' : `sky:${l}` }, $t(K + 'changed', 'Wallpaper changed'))} style={{ flex: 1, height: 130, borderRadius: 16, overflow: 'hidden', borderWidth: cur === l ? 3 : 1, borderColor: cur === l ? CC.sun : CC.line }}><SkyWall land={l} small hour={touched ? hour : undefined} /><Text style={{ position: 'absolute', bottom: 6, alignSelf: 'center', color: '#1A1424', backgroundColor: 'rgba(255,255,255,.8)', borderRadius: 8, paddingHorizontal: 8, overflow: 'hidden', fontWeight: '700' }}>{names[l]}</Text></Pressable>)}</View>
    <SlideBar label={$t(K + 'try', 'See it at')} min={0} max={23.5} step={0.5} unit=" h" color={CC.teal} value={hour} onChange={v => { setTouched(true); setHour(v); }} />
    <Text style={ct.small}>{$t(K + 'why', 'In the chat it always shows the time on your phone. Only you see it.')}</Text></View>;
}
