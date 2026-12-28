import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { useArtId } from '../lib/artId';
// Lift's own look (owner approved 19 Dec, design C-lift; D-settings uses the same sky): an evening sky on top, serif headings,
// a lift as a ticket with a tear line, a coral-to-violet route, a dark floating dock. Colours of the cards and words come from the
// app's tokens (C), so light, dark and glass follow the person's appearance; only the sky and the route keep their own colours.
import { vfs, vsp } from '../theme/tokens';
import React, { useEffect, useRef } from 'react';
import { Animated, Platform, Pressable, StyleSheet, Text, View, type ViewStyle } from 'react-native';
import Svg, { Circle, Defs, LinearGradient, Path, Rect, Stop } from 'react-native-svg';
import { C, S } from '../theme/tokens';
import { DUR } from '../theme/motionTokens';
import { Icon, type IconName } from '../components/Icon';
import { BrandMark } from '../components/BrandMark';
import { useReduceMotion } from '../lib/motion';
import { useSkyline } from '../theme/skylineHooks';
import { loopWorn } from '../theme/skyline';
import { LoopPrint } from '../engines/LoopPrint';
import { OwnBar } from '../navigation/SkylineTabBar';
import { useNavigation } from '@react-navigation/native';
import { t as $t } from '../lib/config';

export const SKY = { night: '#2A1F5C', plum: '#6A3C8F', dusk: '#FF8A5B', sun: '#FFB21E', coral: '#FF6A4D', violet: '#6A4DFF', blue: '#2F6BFF', driver: ['#1D1446', '#3B2A7A', '#6A4DFF'] } as const;
export const SERIF = Platform.select({ ios: 'Georgia', android: 'serif', default: 'Georgia, "Times New Roman", serif' });
export const serif = (size: number, color?: string) => ({ fontFamily: SERIF, fontWeight: '700' as const, fontSize: size, letterSpacing: -0.3, color: color ?? C.ink });
const W = { color: '#fff' }, LOOP_TOP = '#1F52E0';      // the pattern's blue, a step darker: white words stand on it with the print behind them

/** The gradient sky with two soft hills and a setting sun. driver: the violet night of the driver's side. */
export function Sky({ h, driver, round = true, children, style }: { h: number; driver?: boolean; round?: boolean; children?: React.ReactNode; style?: ViewStyle }) {
  const ground = useArtId('liftsky'); const stops = driver ? [[0, SKY.driver[0]], [0.55, SKY.driver[1]], [1, SKY.driver[2]]] : [[0, SKY.night], [0.42, SKY.plum], [0.78, SKY.dusk], [1, SKY.sun]];
  return <View style={[{ minHeight: h, overflow: 'hidden', borderBottomLeftRadius: round ? 32 : 0, borderBottomRightRadius: round ? 32 : 0 }, style]}>
    <Svg width="100%" height="100%" preserveAspectRatio="none" viewBox="0 0 390 100" style={{ position: 'absolute' }} accessibilityElementsHidden importantForAccessibility="no-hide-descendants">
      <Defs><LinearGradient id={ground} x1="0" y1="0" x2="0.25" y2="1">{stops.map(([o, c]) => <Stop key={o} offset={o} stopColor={c as string} />)}</LinearGradient></Defs>
      <Rect width={390} height={100} fill={`url(#${ground})`} />
    </Svg>
    <Svg width="100%" height={110} viewBox="0 0 390 110" preserveAspectRatio="none" style={{ position: 'absolute', bottom: 0 }} accessibilityElementsHidden importantForAccessibility="no-hide-descendants">
      <Circle cx={300} cy={66} r={28} fill="#FFD27A" opacity={0.9} />
      <Path d="M0 74 C60 36 110 56 160 42 C220 26 260 64 320 48 C350 40 375 46 390 40 V110 H0Z" fill="#000" opacity={0.15} />
      <Path d="M0 94 C70 64 130 86 200 72 C270 58 330 90 390 76 V110 H0Z" fill="#000" opacity={0.23} />
    </Svg>
    <View style={{ flex: 1 }}>{children}</View>
  </View>;
}

/** The page top: back, an optional small line above, a serif title, and something on the right. */
export function SkyHead({ title, kicker, sub, big, onBack, right, h = 200, driver, children, top = 0 }: { /** room for the status bar when the band runs up under it */ top?: number; title: string; kicker?: string; sub?: string; big?: boolean; onBack?: () => void; right?: React.ReactNode; h?: number; driver?: boolean; children?: React.ReactNode }) {
  return <Sky h={h + top} driver={driver} style={top ? { paddingTop: top } : undefined}><View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, paddingHorizontal: vsp(20), paddingTop: vsp(14) }}>
    {onBack ? <Pressable onPress={onBack} style={{ minWidth: 44, minHeight: 44, alignItems: "center", justifyContent: "center" }} accessibilityRole="button" accessibilityLabel={$t('app.common.back', 'Back')}><Icon name="back" color="#fff" /></Pressable> : null}
    <View style={{ flex: 1 }}>{kicker ? <Text style={[W, { fontSize: vfs(12), fontWeight: '700', opacity: 0.85 }]}>{kicker}</Text> : null}<Text accessibilityRole="header" style={serif(big ? 32 : 25, '#fff')}>{title}</Text>{sub ? <Text style={[W, { fontSize: vfs(13), opacity: 0.9, marginTop: 2 }]}>{sub}</Text> : null}</View>{right}</View>
    {children}</Sky>;
}

/** A lift as a ticket: top part, a dashed tear line with two notches, then the lower part. */
export function Ticket({ top, bottom, best, onPress, label }: { top: React.ReactNode; bottom?: React.ReactNode; best?: boolean; onPress?: () => void; label?: string }) {
  const Body = onPress ? Pressable : View;
  return <Body onPress={onPress} accessibilityRole={onPress ? 'button' : undefined} accessibilityLabel={label} style={[{ backgroundColor: C.surface, borderRadius: 24, marginBottom: S.md, borderWidth: best ? 2 : 1, borderColor: best ? SKY.coral : C.line }, shadow]}>
    <View style={{ padding: S.lg }}>{top}</View>
    {bottom ? <><View><View style={{ borderTopWidth: 2, borderStyle: 'dashed', borderColor: C.line, marginHorizontal: S.lg }} />{[-13, null].map((l, i) => <View key={i} style={{ position: 'absolute', top: -12, [l === null ? 'right' : 'left']: -13, width: 24, height: 24, borderRadius: 12, backgroundColor: C.bg }} />)}</View>
      <View style={{ padding: S.lg, paddingTop: S.md }}>{bottom}</View></> : null}
  </Body>;
}
export const shadow: ViewStyle = Platform.select({ web: { boxShadow: '0 10px 28px rgba(40,20,60,.12)' } as any, default: { shadowColor: '#2A1430', shadowOpacity: 0.12, shadowRadius: 16, shadowOffset: { width: 0, height: 8 }, elevation: 4 } }) as ViewStyle;

/** The code to say to the driver, one big tile for each digit. */
export function CodeTiles({ code }: { code: string }) {
  return <View accessible accessibilityLabel={`${$t('app.lift.code_word', 'Code')} ${code.split('').join(' ')}`} style={{ flexDirection: 'row', gap: 10, justifyContent: 'center' }}>{code.split('').map((d, i) => <View key={i} style={{ width: 56, height: 64, borderRadius: 18, backgroundColor: C.track, alignItems: 'center', justifyContent: 'center' }}><Text style={serif(32)}>{d}</Text></View>)}</View>;
}

/** The coral-to-violet bar of a trip that is on its way; the vehicle glides along it. */
export function TripBar({ part }: { part: number }) {
  const way = useArtId('trip'); const still = useReduceMotion(); const x = useRef(new Animated.Value(part)).current;
  useEffect(() => { if (still) x.setValue(part); else Animated.timing(x, { toValue: part, duration: DUR.emphasis, useNativeDriver: false }).start(); }, [part, still]);
  const w = x.interpolate({ inputRange: [0, 1], outputRange: ['0%', '100%'] });
  return <View style={{ height: 10, borderRadius: 5, backgroundColor: C.track, marginVertical: S.lg }} accessibilityLabel={$t('app.lift.look.trip_progress', 'How far the ride has come')} accessibilityRole="progressbar" accessibilityValue={{ min: 0, max: 100, now: Math.round(part * 100) }}>
    <Animated.View style={{ width: w, height: 10, borderRadius: 5, overflow: 'hidden' }}><Svg width="100%" height={10}><Defs><LinearGradient id={way} x1="0" x2="1"><Stop offset="0" stopColor={SKY.coral} /><Stop offset="1" stopColor={SKY.violet} /></LinearGradient></Defs><Rect width="100%" height={10} fill={`url(#${way})`} /></Svg></Animated.View></View>;
}

/** The warm button: coral to gold. driver: violet to blue. */
export function GoButton({ title, onPress, disabled, icon, driver }: { title: string; onPress: () => void; disabled?: boolean; icon?: IconName; driver?: boolean }) {
  const fill = useArtId('go'); const [a, b] = driver ? [SKY.violet, SKY.blue] : [SKY.coral, SKY.sun];
  return <Pressable onPress={onPress} disabled={disabled} accessibilityRole="button" accessibilityState={{ disabled: !!disabled }} style={({ pressed }) => [{ height: 56, borderRadius: 20, overflow: 'hidden', opacity: disabled ? 0.5 : 1, transform: [{ scale: pressed ? 0.98 : 1 }] }]}>
    <Svg width="100%" height={56} style={{ position: 'absolute' }}><Defs><LinearGradient id={fill} x1="0" x2="1" y1="0" y2="1"><Stop offset="0" stopColor={a} /><Stop offset="1" stopColor={b} /></LinearGradient></Defs><Rect width="100%" height={56} fill={`url(#${fill})`} /></Svg>
    <View style={{ flex: 1, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 10 }}>{icon ? <Icon name={icon} color="#fff" /> : null}<Text style={{ flexShrink: 1, color: '#fff', fontWeight: '800', fontSize: vfs(16) }}>{title}</Text></View></Pressable>;
}

export type DockTab = 'ride' | 'give' | 'trips' | 'choice';
const TABS: [DockTab, IconName, string, string, string][] = [['ride', 'pin', 'app.lift.dock_ride', 'Ride', 'LiftGo'], ['give', 'motion', 'app.lift.dock_give', 'Give', 'LiftWork'], ['trips', 'archive', 'app.lift.dock_trips', 'Trips', 'LiftMine'], ['choice', 'gear', 'app.lift.dock_choice', 'Choice', 'LiftChoice']];
/** Lift's own floating dock (instead of the bar of the other modules). Only the pages that are there for this person. */
export function Dock({ on, navigation, hide = [] }: { on: DockTab; navigation: any; hide?: DockTab[] }) {
  const sky = useSkyline('glow');
  if (sky) return <OwnBar sky={sky} make={{ label: $t('app.lift.find', 'Find a lift'), onPress: () => navigation.navigate('LiftFind') }} items={TABS.filter(t => !hide.includes(t[0])).map(([k, ic, key, en, route]) => ({ key: `lift_${k}`, icon: ic, label: $t(key, en), focused: k === on, onPress: () => { if (k !== on) navigation.navigate(route); } }))} />;
  return <View style={[{ position: 'absolute', left: 16, right: 16, bottom: 18, height: 66, borderRadius: 26, backgroundColor: C.ink, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-around' }, shadow]} accessibilityRole="tablist">
    {TABS.filter(t => !hide.includes(t[0])).map(([k, ic, key, en, route]) => { const me = k === on; return <Pressable key={k} accessibilityRole="tab" accessibilityState={{ selected: me }} onPress={() => { if (!me) navigation.navigate(route); }} style={{ alignItems: 'center', gap: 3, opacity: me ? 1 : 0.6, minWidth: 60 }}>
      <View style={me ? { width: 46, height: 30, borderRadius: 15, backgroundColor: SKY.coral, alignItems: 'center', justifyContent: 'center' } : null}><Icon name={ic} color={me ? '#fff' : C.bg} size={20} /></View><Text style={{ color: C.bg, fontSize: vfs(11), fontWeight: '700' }}>{$t(key, en)}</Text></Pressable>; })}</View>;
}

/** Lift's opening: the brand mark rises with the evening sky (600 ms, none with reduced motion), then the page. */
export function LiftSplash({ onDone }: { onDone: () => void }) {
  const still = useReduceMotion(); const y = useRef(new Animated.Value(still ? 0 : 24)).current; const o = useRef(new Animated.Value(still ? 1 : 0)).current;
  useEffect(() => { if (still) { const t = setTimeout(onDone, 250); return () => clearTimeout(t); } Animated.parallel([Animated.timing(y, { toValue: 0, duration: DUR.emphasis, useNativeDriver: true }), Animated.timing(o, { toValue: 1, duration: DUR.emphasis, useNativeDriver: true })]).start(); const t = setTimeout(onDone, 1100); return () => clearTimeout(t); }, []);
  return <Sky h={0} round={false} style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, height: undefined, zIndex: 9 }}>
    <Animated.View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', opacity: o, transform: [{ translateY: y }] }}><BrandMark size={88} /><Text style={[serif(38, '#fff'), { marginTop: 20 }]}>{$t('app.lift.lift_name', 'Lift')}</Text><Text style={{ color: '#fff', opacity: 0.9, marginTop: 6 }}>{$t('app.lift.splash_line', 'With somebody going your way')}</Text></Animated.View></Sky>;
}

/** The sky header for a whole page (C/D redesign): back when there is a page to go back to. */
export function SkyTop({ title, sub, right, children, h = 150, lift }: { /** a page of Lift keeps its evening sky */ lift?: boolean; title: string; sub?: string; right?: React.ReactNode; children?: React.ReactNode; h?: number }) {
  const nav = useNavigation<any>(); const back = nav?.canGoBack?.() ? () => nav.goBack() : undefined;
  const ins = useSafeAreaInsets();   // owner 20 Dec: the band runs up under the status bar, like the warm header
  // the newest pattern (27 Dec, features.loopLook): Settings, Pings and Search wear the blue with the loop print, not Lift's evening sky
  if (loopWorn() && !lift) return <View style={{ marginHorizontal: -(S.lg + 4), marginTop: -(ins.top + 8), marginBottom: S.lg, minHeight: Math.min(h, 170) + ins.top, paddingTop: ins.top + vsp(14), paddingBottom: S.lg, borderBottomLeftRadius: 32, borderBottomRightRadius: 32, overflow: 'hidden', backgroundColor: LOOP_TOP, justifyContent: 'space-between', gap: S.md }}>
    <View pointerEvents="none" style={[StyleSheet.absoluteFill, { opacity: 0.16 }]} accessibilityElementsHidden importantForAccessibility="no-hide-descendants"><LoopPrint who={title} cols={9} rows={4} /></View>
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, paddingHorizontal: vsp(20) }}>
      {back ? <Pressable onPress={back} style={{ minWidth: 44, minHeight: 44, alignItems: 'center', justifyContent: 'center' }} accessibilityRole="button" accessibilityLabel={$t('app.common.back', 'Back')}><Icon name="back" color="#fff" /></Pressable> : null}
      <View style={{ flex: 1, minWidth: 0 }}><Text accessibilityRole="header" style={{ color: '#fff', fontSize: vfs(27), fontWeight: '800', letterSpacing: -0.4 }}>{title}</Text>{sub ? <Text style={{ color: '#fff', fontSize: vfs(14), marginTop: 2 }}>{sub}</Text> : null}</View>{right}</View>
    {children}</View>;
  return <View style={{ marginHorizontal: -(S.lg + 4), marginTop: -(ins.top + 8), marginBottom: S.lg }}><SkyHead title={title} sub={sub} right={right} onBack={back} h={h} top={ins.top}>{children}</SkyHead></View>;
}
