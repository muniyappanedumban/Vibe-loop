// Five feelings (features.fiveFeels, OFF): a tap is the like of today; held a moment it offers five feelings, each our ring and dot in another shape. The server counts it as one like.
import React, { useEffect, useRef } from 'react';
import { Animated, Platform, Pressable, Text, View } from 'react-native';
import Svg, { Circle, Ellipse, Path } from 'react-native-svg';
import { Icon } from '../components/Icon';
import { t as $t } from '../lib/config';
import { useReduceMotion } from '../lib/motion';
import { DUR } from '../theme/motionTokens';
import { C, S, vfs } from '../theme/tokens';
import { useChoice } from './choice';
import { FEELS, feelsOn, isFeel } from './feelRules';

export { isFeel };
const K = 'app.engines.Feels.', ALL = FEELS.map(k => k.slice(2)), TONE: Record<string, string> = { f_obsessed: '#E11D55', f_iconic: '#C77800', f_crying: '#1B7FE0', f_calm: '#0E9170', f_unreal: '#8B4DF0' }, DOT = '#FFB21E';
export const feelName = (k?: string | null): string | null => (k === 'f_obsessed' ? $t(K + 'obsessed', 'Obsessed') : k === 'f_iconic' ? $t(K + 'iconic', 'Iconic') : k === 'f_crying' ? $t(K + 'crying', 'Crying') : k === 'f_calm' ? $t(K + 'calm', 'Calm') : k === 'f_unreal' ? $t(K + 'unreal', 'Unreal') : null);
/** The same offer for a keyboard (arrow up) and for a screen reader, which can't hold a button. */
export const feelWays = (open: () => void, mine?: string): any => ({ ...(feelName(mine) ? { accessibilityValue: { text: feelName(mine) } } : {}), accessibilityHint: $t(K + 'hold', 'Hold for more feelings'), accessibilityActions: [{ name: 'longpress', label: $t(K + 'hold', 'Hold for more feelings') }], onAccessibilityAction: (e: any) => { if (e.nativeEvent.actionName === 'longpress') open(); }, ...(Platform.OS === 'web' ? { onKeyDown: (e: any) => { if (e.key === 'ArrowUp') { e.preventDefault(); open(); } } } : {}) });

export function FeelFace({ k, size = 34 }: { k: string; size?: number }) {
  const l = { fill: 'none', stroke: TONE[k] ?? C.violet, strokeWidth: 6.5, strokeLinecap: 'round', strokeLinejoin: 'round' } as const;
  return <Svg width={size} height={size} viewBox="0 0 48 48">{k === 'f_obsessed' ? <><Circle cx={24} cy={24} r={17} {...l} /><Circle cx={24} cy={24} r={8} fill={DOT} /></>
    : k === 'f_iconic' ? <><Path d="M24 5 28.5 17.5 42 18 31.5 26.5 35 39.5 24 32 13 39.5 16.5 26.5 6 18 19.5 17.500Z" {...l} strokeWidth={5} /><Circle cx={24} cy={24} r={4.5} fill={DOT} /></>
    : k === 'f_crying' ? <><Path d="M10 14A17 17 0 1 0 38 14" {...l} /><Circle cx={24} cy={18} r={6} fill={DOT} /></>
    : k === 'f_calm' ? <><Path d="M5 27q9.500-13 19 0t19 0" {...l} /><Circle cx={24} cy={12} r={5} fill={DOT} /></>
    : <><Ellipse cx={24} cy={24} rx={19} ry={8} {...l} strokeWidth={5} /><Ellipse cx={24} cy={24} rx={19} ry={8} transform="rotate(62 24 24)" {...l} strokeWidth={5} /><Circle cx={24} cy={24} r={5} fill={DOT} /></>}</Svg>;
}
function Rise({ i, children }: { i: number; children: React.ReactNode }) {
  const rm = useReduceMotion(), v = useRef(new Animated.Value(rm ? 1 : 0)).current;
  useEffect(() => { if (rm) { v.setValue(1); return; } const a = Animated.timing(v, { toValue: 1, duration: DUR.quick, delay: i * DUR.tick, useNativeDriver: true }); a.start(); return () => a.stop(); }, [rm, v, i]);
  return <Animated.View style={{ opacity: v, transform: [{ translateY: v.interpolate({ inputRange: [0, 1], outputRange: [14, 0] }) }, { scale: v.interpolate({ inputRange: [0, 1], outputRange: [0.7, 1] }) }] }}>{children}</Animated.View>;
}
/** The offer under the post. The plus opens the library of all reactions, as before. */
export function FeelDial({ mine, count, onPick, onMore }: { mine?: string; count: (k: string) => string; onPick: (k: string) => void; onMore: () => void }) {
  const on = feelsOn(useChoice<string[]>('feelKinds', ALL)), cell = { width: 58, minHeight: 60, borderRadius: 16, alignItems: 'center', justifyContent: 'center' } as const, word = { fontSize: vfs(11), fontWeight: '700', color: C.ink } as const;
  return <View accessibilityRole="menu" accessibilityLabel={$t(K + 'ask', 'How does it feel?')} style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, marginHorizontal: S.md, marginTop: S.sm, padding: S.sm, borderRadius: 22, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line }}>
    {on.map((k, i) => <Rise key={k} i={i}><Pressable onPress={() => onPick(k)} accessibilityRole="menuitem" accessibilityState={{ selected: mine === k }} accessibilityLabel={`${feelName(k)}${count(k) ? `, ${count(k)}` : ''}`} style={[cell, mine === k && { backgroundColor: C.violetSoft }]}><FeelFace k={k} /><Text style={word} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{feelName(k)}</Text></Pressable></Rise>)}
    <Pressable onPress={onMore} accessibilityRole="menuitem" accessibilityLabel={$t('app.screens.Social.more_reactions', 'More reactions')} style={cell}><View style={{ width: 34, height: 34, borderRadius: 12, backgroundColor: C.violetSoft, alignItems: 'center', justifyContent: 'center' }}><Icon name="plus" size={18} color={C.violet} /></View><Text style={word} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{$t(K + 'more', 'More')}</Text></Pressable></View>;
}
/** What others felt. Shown also when the switch is off again: people gave them, and they are part of the number beside the ring. */
export function FeelStrip({ of }: { of?: Record<string, number> | null }) {
  const l = FEELS.filter(k => (of?.[k] ?? 0) > 0); if (!l.length) return null;
  return <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, paddingHorizontal: S.md, paddingTop: S.sm }}>{l.map(k => <View key={k} accessible accessibilityLabel={`${feelName(k)}, ${of![k]}`} style={{ flexDirection: 'row', alignItems: 'center', gap: 3, backgroundColor: C.bg, borderRadius: 14, paddingLeft: 3, paddingRight: S.sm }}><FeelFace k={k} size={22} /><Text style={{ fontSize: vfs(11), fontWeight: '700', color: C.ink }}>{of![k]}</Text></View>)}</View>;
}
