// The approved warm look (owner 19 Dec, rounds C and D): a header with a sun in a ring, picture tiles, a + on cards, the bar
// "buy a little more for a cheaper delivery". Drawn on every page (owner 19 Dec: the real app must look new); glass needs features.skyline.
// Colours are the shared round C/D palette (theme/tokens.ts, skyline.ts): blue, coral, violet, sun; no green.
// Light, dark and glass: the colours come from the person's mode; nothing here hides a switch or a part.
import { PageRules } from './RulesButton';
import { useArtId } from '../lib/artId';
import { LOOK, S, vfs, vsp } from '../theme/tokens';
import React from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import Svg, { Circle, Defs, LinearGradient, Path, Rect, Stop } from 'react-native-svg';
import { useSkyline } from '../theme/skylineHooks';
import { isDark } from '../theme/appearance';
import { Icon, type IconName } from './Icon';
import { t as $t, useFeature } from '../lib/config';
import { useNavigation } from '@react-navigation/native';
import { num } from '../lib/locale';
import { nearEnd } from '../lib/rtl';

export type WarmKind = 'shop' | 'travel' | 'worth' | 'jobs';
/** Top and bottom of each part's header: every part its own, none green. */
export const WARM_SKY: Record<WarmKind, readonly [string, string, string]> = { shop: ['#D24426', '#FF6A4D', '#FFB21E'], travel: ['#6A4DFF', '#FF6A4D', '#FFB21E'], worth: ['#2F6BFF', '#6A4DFF', '#FF6A4D'], jobs: ['#0E1838', '#2F6BFF', '#6A4DFF'] };
export const CORAL = '#FF6A4D', AMBER = '#FFB21E';

/** The warm colours in the person's mode (light or dark; glass only while Skyline allows it). */
export function useWarm() {
  const sky = useSkyline('glow'); const mode = sky ? sky.mode : (isDark('social') ? 'dark' : 'light');
  const dark = mode !== 'light', glass = mode === 'glass';
  return { mode, accent: CORAL, amber: AMBER, ink: dark ? '#EEF2FF' : '#0E1838', soft: dark ? '#9AA6D1' : '#4A557E', line: dark ? '#232C50' : '#E3E8F7',
    card: glass ? 'rgba(255,255,255,0.10)' : dark ? '#151C36' : '#FFFFFF', tile: glass ? 'rgba(255,255,255,0.14)' : dark ? '#1D2647' : '#FFF0EC', bg: dark ? '#0B1022' : '#F3F6FF' };
}
export type Warm = NonNullable<ReturnType<typeof useWarm>>;

export function SunRing({ size = 18 }: { size?: number }) {
  return <Svg width={size} height={size} viewBox="0 0 64 64" accessibilityElementsHidden importantForAccessibility="no"><Rect width="64" height="64" rx="16" fill="#2F6BFF" />
    <Circle cx="32" cy="32" r="18" fill="none" stroke="#fff" strokeWidth="6.5" strokeLinecap="round" strokeDasharray="86 27" transform="rotate(-20 32 32)" /><Circle cx="32" cy="32" r="7.5" fill={AMBER} /></Svg>;
}

/** The header of a part: its own colours, a sun in a ring, the line with the logo, a big title, and room for the search box. */
export function WarmHeader({ kind, label, title, sub, right, children }: { kind: WarmKind; label: string; title: string; sub?: string; right?: React.ReactNode; children?: React.ReactNode }) {
  const ground = useArtId('wh-' + kind); const w = useWarm(); const [a, b, c] = WARM_SKY[kind]; const nav = useNavigation<any>(); const back = nav?.canGoBack?.(); const op = w?.mode === 'glass' ? 0.82 : 1; const ins = useSafeAreaInsets();
  // owner 20 Dec: the band runs edge to edge (Screen's side padding) and up under the status bar; every line stays inside it
  return <View style={{ marginHorizontal: -(S.lg + 4), marginTop: -(ins.top + 8), marginBottom: 12, paddingHorizontal: S.lg + 4, paddingTop: ins.top + vsp(10), paddingBottom: vsp(18), overflow: 'hidden', borderBottomLeftRadius: 26, borderBottomRightRadius: 26 }}>
    <View pointerEvents="none" style={StyleSheet.absoluteFill}><Svg width="100%" height="100%" preserveAspectRatio="none" viewBox="0 0 390 240" accessibilityElementsHidden importantForAccessibility="no">
      <Defs><LinearGradient id={ground} x1="0" y1="0" x2="0" y2="1"><Stop offset="0" stopColor={a} stopOpacity={op} /><Stop offset="0.65" stopColor={b} stopOpacity={op} /><Stop offset="1" stopColor={c} stopOpacity={op} /></LinearGradient></Defs>
      <Rect width="390" height="240" fill={`url(#${ground})`} />
      <Path d="M0 206q60-26 120 0t130 0 140 0v40H0z" fill="#FFFFFF" opacity={0.14} /></Svg></View>
    <View pointerEvents="none" style={{ position: 'absolute', ...nearEnd(22), top: ins.top + 12, width: 64, height: 64, borderRadius: 32, borderWidth: 2, borderStyle: 'dashed', borderColor: '#FFD36B', opacity: 0.8, alignItems: 'center', justifyContent: 'center' }}><View style={{ width: 44, height: 44, borderRadius: 22, backgroundColor: '#FFD36B', opacity: 0.9 }} /></View>{/* a round sun: inside the stretched picture it came out as an oval */}
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}>{back ? <Pressable onPress={() => nav.goBack()} accessibilityRole="button" accessibilityLabel={$t('app.warm.back', 'Back')} style={{ width: 44, height: 44, marginLeft: -11, marginVertical: -11, marginRight: -7, alignItems: 'center', justifyContent: 'center' }}><Icon name="back" size={22} color="#fff" /></Pressable> : null}<SunRing /><Text style={{ color: '#fff', fontSize: vfs(11.5), fontWeight: '800', letterSpacing: 0.5, flex: 1 }} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{label.toUpperCase()}</Text><PageRules color="#fff" />{right ? <View style={{ backgroundColor: 'rgba(14,24,56,0.42)', borderRadius: 12, paddingHorizontal: 4 }}>{right}</View> : null}</View>
    <Text accessibilityRole="header" style={{ color: '#fff', fontSize: vfs(28), lineHeight: 32, fontWeight: '800', marginTop: 8 }}>{title}</Text>
    {sub ? <Text style={{ color: '#fff', opacity: 0.92, fontSize: vfs(13), marginTop: 2 }}>{sub}</Text> : null}
    {children ? <View style={{ marginTop: 12 }}>{children}</View> : null}
  </View>;
}

/** Picture tiles, three in a row. */
export function WarmTiles({ items }: { items: { key: string; name: string; icon: IconName; onPress: () => void }[] }) {
  const w = useWarm(); const lc = useFeature('lookCompact'); if (!w) return null;      // compact look: lower tiles, the shared corner and icon size
  return <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: lc ? LOOK.rowGap : 9, marginBottom: 6 }}>{items.map(x => <Pressable key={x.key} onPress={x.onPress} accessibilityRole="button" accessibilityLabel={x.name}
    style={({ pressed }) => ({ width: '31.5%', height: lc ? 84 : 108, borderRadius: lc ? LOOK.cardRadius : 20, backgroundColor: w.card, borderWidth: 1, borderColor: w.line, padding: vsp(9), overflow: 'hidden', transform: [{ translateY: pressed ? 2 : 0 }] })}>
    <Text numberOfLines={2} style={{ color: w.ink, fontSize: vfs(12), fontWeight: '800' }}>{x.name}</Text>
    <View style={{ position: 'absolute', bottom: 8, alignSelf: 'center', width: lc ? 40 : 52, height: lc ? 40 : 52, borderRadius: lc ? 14 : 18, backgroundColor: w.tile, alignItems: 'center', justifyContent: 'center' }}><Icon name={x.icon} size={lc ? LOOK.icon : 26} color={w.accent} /></View></Pressable>)}</View>;
}

/** The round + on a card. */
export function PlusButton({ onPress, label, busy }: { onPress: () => void; label: string; busy?: boolean }) {
  return <Pressable onPress={onPress} disabled={busy} accessibilityRole="button" accessibilityLabel={label}      /* 44 to the finger, 32 to the eye: a browser knows no hitSlop */
    style={({ pressed }) => ({ position: 'absolute', right: 1, bottom: 1, width: 44, height: 44, alignItems: 'center', justifyContent: 'center', opacity: busy ? 0.6 : 1, transform: [{ scale: pressed ? 0.92 : 1 }] })}>
    <View style={{ width: 32, height: 32, borderRadius: 11, backgroundColor: CORAL, alignItems: 'center', justifyContent: 'center' }}>
      <Text style={{ color: '#fff', fontWeight: '800', fontSize: vfs(21), lineHeight: 23 }}>+</Text></View></Pressable>;
}

/** "Buy ₹X more and the delivery costs less": only from what the server said (cart parts' next), never guessed. */
export function MoreForLess({ more, have, free, onCart, count }: { more: number; /** what is in the cart now, for the bar */ have: number; free: boolean; onCart?: () => void; count?: number }) {
  const w = useWarm(); if (!w || more <= 0) return null;
  const rupees = `₹${num(Math.ceil(more / 100))}`;
  return <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10, backgroundColor: w.card, borderWidth: 1, borderColor: w.line, borderRadius: 18, padding: vsp(12), marginVertical: 8 }}>
    <View style={{ flex: 1 }}><Text style={{ color: w.ink, fontWeight: '700', fontSize: vfs(13) }}>{(free ? $t('app.warm.more_free', '{n} more for free delivery') : $t('app.warm.more_less', '{n} more for a cheaper delivery')).replace('{n}', rupees)}</Text>
      <View style={{ height: 6, borderRadius: 6, backgroundColor: w.line, marginTop: 6, overflow: 'hidden' }}><View style={{ width: `${Math.round(100 * have / Math.max(1, have + more))}%`, height: 6, backgroundColor: CORAL }} /></View></View>
    {onCart ? <Pressable hitSlop={{ top: 6, bottom: 6, left: 4, right: 4 }} onPress={onCart} accessibilityRole="button" style={{ backgroundColor: CORAL, borderRadius: 12, paddingVertical: vsp(8), paddingHorizontal: vsp(11) }}><Text style={{ color: '#fff', fontWeight: '800', fontSize: vfs(12.5) }}>{count ? $t('app.warm.cart_n', 'Cart · {n}').replace('{n}', String(count)) : $t('app.warm.cart', 'Cart')}</Text></Pressable> : null}
  </View>;
}

/** Worth it ring (round D): how full = the real average out of five from people's reviews; empty when nobody rated yet. */
export function ScoreRing({ value, of = 5, size = 56, label }: { value: number | null; of?: number; size?: number; label: string }) {
  const w = useWarm(); const r = (size - 8) / 2, len = 2 * Math.PI * r, part = value === null ? 0 : Math.max(0, Math.min(1, value / of));
  return <View accessibilityRole="image" accessibilityLabel={label} style={{ width: size, height: size, alignItems: 'center', justifyContent: 'center' }}>
    <Svg width={size} height={size} style={{ position: 'absolute' }}><Circle cx={size / 2} cy={size / 2} r={r} stroke={w.line} strokeWidth={6} fill="none" />
      <Circle cx={size / 2} cy={size / 2} r={r} stroke={CORAL} strokeWidth={6} fill="none" strokeLinecap="round" strokeDasharray={`${len * part} ${len}`} transform={`rotate(-90 ${size / 2} ${size / 2})`} /></Svg>
    <Text style={{ color: w.ink, fontWeight: '800', fontSize: size / 4 }}>{value === null ? '–' : value.toFixed(1)}</Text></View>;
}
