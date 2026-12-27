// The pages of the shop and of help at home in the LoopVib look (features.loopLook; package of 27 Dec, serve.tsx and book.tsx). Look OFF: `children`, what the page always drew.
// Only drawing: what can be chosen, prices and rules stay with the pages and the server.
import React from 'react';
import { PixelRatio, Pressable, ScrollView, Text, View } from 'react-native';
import Svg, { Circle } from 'react-native-svg';
import { Icon, type IconName } from '../components/Icon';
import { t as $t, useSwitch } from '../lib/config';
import { inkOn } from '../lib/contrast';
import { dayBits, dayOf, dayShort, timeOf } from '../lib/shopBookRules';
import { C, S, T, vfs, vsp } from '../theme/tokens';

const YELLOW = '#FFB21E', DARK = '#1C1200', GROUNDS = ['#FFB21E', '#8FD3FF', '#FF9BD0', '#C8F04A', '#CDB8FF'];      // dark words stand on each of them with enough contrast
/** The days as tiles: the weekday small, the number large. */
export function DayTiles({ days, value, onDay, children }: { days: string[]; value: string; onDay: (d: string) => void; children: React.ReactElement }) {
  if (!useSwitch('loopLook')) return children;
  const today = dayOf(Date.now());
  return <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm, paddingBottom: S.sm }}>{days.map(d => { const on = d === value, b = dayBits(d), ink = on ? inkOn(C.violet) : C.ink; return <Pressable key={d} onPress={() => onDay(d)}
    accessibilityRole="button" accessibilityLabel={dayShort(d)} accessibilityState={{ selected: on }} style={{ minWidth: 74, minHeight: 78, borderRadius: 24, padding: vsp(10), alignItems: 'center', justifyContent: 'center', backgroundColor: on ? C.violet : C.surface, borderWidth: 1, borderColor: on ? C.violet : C.line }}>
    <Text style={{ color: on ? ink : C.inkSoft, fontSize: vfs(13) }}>{d === today ? $t('app.shop.look.today', 'Today') : b.week}</Text><Text style={{ color: ink, fontSize: vfs(22), fontWeight: '800' }}>{b.day}</Text><Text style={{ color: on ? ink : C.inkSoft, fontSize: vfs(12) }}>{b.month}</Text></Pressable>; })}</ScrollView>;
}
/** The free times as tiles large enough for a thumb. A full one stays in its place, crossed out, and is read as full. */
export function TimeTiles({ times, full = [], fullWord, value, onTime, children }: { times: number[]; full?: number[]; fullWord?: (at: number) => string; value: number | null; onTime: (at: number) => void; children: React.ReactElement }) {
  if (!useSwitch('loopLook')) return children;
  return <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{[...times, ...full].sort((a, b) => a - b).map(at => { const on = at === value; if (full.includes(at)) return <View key={at} accessible accessibilityLabel={fullWord?.(at)} style={{ minWidth: 80, minHeight: 48, borderRadius: 18, paddingHorizontal: vsp(12), alignItems: 'center', justifyContent: 'center', borderWidth: 1, borderColor: C.line }}><Text style={[T.small, { textDecorationLine: 'line-through' }]}>{timeOf(at)}</Text></View>; return <Pressable key={at} onPress={() => onTime(at)} accessibilityRole="button" accessibilityState={{ selected: on }}
    style={{ minWidth: 80, minHeight: 48, borderRadius: 18, paddingHorizontal: vsp(12), alignItems: 'center', justifyContent: 'center', backgroundColor: on ? C.violet : C.surface, borderWidth: 1, borderColor: on ? C.violet : C.line }}>
    <Text style={{ color: on ? inkOn(C.violet) : C.ink, fontWeight: '600', fontSize: vfs(15) }}>{timeOf(at)}</Text></Pressable>; })}</View>;
}
/** A number with a round minus and plus. */
export function CountStep({ value, least, most, less, more, onChange, children }: { value: number; least: number; most: number; less: string; more: string; onChange: (n: number) => void; children: React.ReactElement }) {
  if (!useSwitch('loopLook')) return children;
  const round = (label: string, sign: string, off: boolean, to: number) => <Pressable onPress={() => onChange(to)} disabled={off} accessibilityRole="button" accessibilityLabel={label} accessibilityState={{ disabled: off }}
    style={{ width: 48, height: 48, borderRadius: 24, alignItems: 'center', justifyContent: 'center', backgroundColor: C.violetSoft, opacity: off ? 0.4 : 1 }}><Text maxFontSizeMultiplier={1.3} style={{ color: C.ink, fontSize: 24, lineHeight: 28, fontWeight: '700' }}>{sign}</Text></Pressable>;
  return <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, marginVertical: S.sm }}>{round(less, '−', value <= least, value - 1)}<Text accessibilityLiveRegion="polite" style={{ minWidth: 40, textAlign: 'center', color: C.ink, fontSize: vfs(26), fontWeight: '800' }}>{value}</Text>{round(more, '+', value >= most, value + 1)}</View>;
}
/** One of a few kinds as coloured tiles; the chosen one has a frame. */
export function KindTiles({ kinds, value, icon, onPick, children }: { kinds: { id: string; name: string; note?: string }[]; value: string | null; icon: IconName | ((id: string) => IconName); onPick: (id: string) => void; children: React.ReactElement }) {
  if (!useSwitch('loopLook')) return children;
  const wide = PixelRatio.getFontScale() > 1.3;      // large letters: one in a row, so no word is broken
  return <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{kinds.map((k, i) => { const on = k.id === value; return <Pressable key={k.id} onPress={() => onPick(k.id)} accessibilityRole="button" accessibilityState={{ selected: on }}
    style={{ flexGrow: 1, flexBasis: wide ? '100%' : '44%', minHeight: 104, borderRadius: 26, padding: S.md, justifyContent: 'space-between', gap: S.sm, backgroundColor: GROUNDS[i % GROUNDS.length], borderWidth: 4, borderColor: on ? C.violet : 'transparent' }}>
    <Icon name={on ? 'check' : typeof icon === 'function' ? icon(k.id) : icon} size={26} color="#14101C" /><Text style={{ color: '#14101C', fontSize: vfs(17), fontWeight: '800' }}>{k.name}</Text>{k.note ? <Text style={{ color: '#14101C', fontSize: vfs(14) }}>{k.note}</Text> : null}</Pressable>; })}</View>;
}
/** How far an order is: a ring round its picture. Read as the words beside it, so it says nothing itself. */
export function PartRing({ done, of, size = 72, children }: { done: number; of: number; size?: number; children: React.ReactElement }) {
  if (!useSwitch('loopLook')) return children;
  const r = (size - 8) / 2, len = 2 * Math.PI * r, part = of > 0 ? Math.max(0, Math.min(1, done / of)) : 0;
  return <View accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={{ width: size, height: size, alignItems: 'center', justifyContent: 'center' }}><Svg width={size} height={size} style={{ position: 'absolute' }}>
    <Circle cx={size / 2} cy={size / 2} r={r} stroke={C.line} strokeWidth={7} fill="none" />{part ? <Circle cx={size / 2} cy={size / 2} r={r} stroke={C.violet} strokeWidth={7} fill="none" strokeLinecap="round" strokeDasharray={`${len * part} ${len}`} transform={`rotate(-90 ${size / 2} ${size / 2})`} /> : null}</Svg>{children}</View>;
}
/** The day and time of a visit as a yellow tile. Look OFF: nothing, the page has the time in its own line. */
export function DateTile({ at }: { at: number }) {
  if (!useSwitch('loopLook')) return null;
  return <View accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={{ minWidth: 78, minHeight: 82, borderRadius: 22, padding: vsp(8), backgroundColor: YELLOW, alignItems: 'center', justifyContent: 'center' }}>
    <Text style={{ color: DARK, fontSize: vfs(27), fontWeight: '800' }}>{dayBits(dayOf(at)).day}</Text><Text style={[T.small, { color: DARK, fontWeight: '600' }]}>{timeOf(at)}</Text></View>;
}
