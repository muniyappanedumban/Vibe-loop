// The approved C look of Ads Manager (owner 19 Dec, "DESIGN APPROVED"): a gradient money header, a warm step rail,
// a budget dial and a floating dock. Only looks: every number comes from the server and every button opens a page that was already there.
import { vfs, vsp, LOOK } from '../theme/tokens';
import { readOn } from '../lib/contrast';
import { useFeature } from '../lib/config';
import React from 'react';
import { View, Text, Pressable } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import Svg, { Circle, Defs, LinearGradient as SG, Stop } from 'react-native-svg';
import { C, T } from '../theme/tokens';
import { Icon } from '../components/Icon';
import { useSkyline } from '../theme/skylineHooks';
import { OwnBar } from '../navigation/SkylineTabBar';
import { TourSpot } from '../components/Tour';
import { num } from '../lib/locale';

export const WARM = ['#ff6a4d', '#ff8a4d', '#ffb21e'] as const;
const HERO = ['#1a1470', '#2f6bff', '#ff6a4d'] as const;

/** The gradient header: a big number and up to three small cards under it. */
export function CHero({ label, value, sub, kpis = [] }: { label: string; value: string; sub?: string; kpis?: { label: string; value: string }[] }) {
  if (useFeature('lookCompact')) return <View style={{ backgroundColor: C.surface, borderRadius: LOOK.cardRadius, borderWidth: LOOK.border, borderColor: C.line, padding: LOOK.cardPad, marginBottom: 12 }}>
    <Text style={[T.small, { color: C.inkSoft }]}>{label}</Text>
    <Text accessibilityRole="header" style={{ color: readOn('#2F6BFF', C.surface), fontSize: vfs(26), fontWeight: '800', letterSpacing: -0.5 }} numberOfLines={1} adjustsFontSizeToFit>{value}</Text>
    {sub ? <Text style={{ color: readOn('#6A4DFF', C.surface), fontWeight: '700', fontSize: vfs(12), marginTop: 2 }}>{sub}</Text> : null}
    {kpis.length ? <View style={{ flexDirection: 'row', gap: LOOK.rowGap, marginTop: LOOK.rowGap }}>{kpis.slice(0, 3).map(k =>
      <View key={k.label} style={{ flex: 1, backgroundColor: C.bg, borderRadius: 12, padding: 8 }}>
        <Text style={[T.tiny, { color: C.inkSoft }]} numberOfLines={1} adjustsFontSizeToFit>{k.label}</Text><Text style={{ color: C.ink, fontSize: vfs(15), fontWeight: '800' }} numberOfLines={1} adjustsFontSizeToFit>{k.value}</Text></View>)}</View> : null}
  </View>;      // 19 Dec compact look (lookCompact OFF = the warm hero below)
  return <View style={{ marginBottom: kpis.length ? 8 : 16 }}>
    <LinearGradient colors={HERO as any} locations={[0, 0.6, 1]} start={{ x: 0, y: 1 }} end={{ x: 1, y: 0 }} style={{ borderRadius: 30, padding: vsp(14), paddingBottom: kpis.length ? 40 : 22 }}>
      <Text style={[T.small, { color: '#fff', opacity: 0.85 }]}>{label}</Text>
      <Text accessibilityRole="header" style={{ color: '#fff', fontSize: vfs(30), fontWeight: '800', letterSpacing: -1 }} numberOfLines={1} adjustsFontSizeToFit>{value}</Text>
      {sub ? <View style={{ alignSelf: 'flex-start', backgroundColor: '#ffb21e', borderRadius: 999, paddingHorizontal: vsp(10), paddingVertical: vsp(3), marginTop: 6 }}><Text style={{ color: '#2a1600', fontWeight: '800', fontSize: vfs(12) }}>{sub}</Text></View> : null}
    </LinearGradient>
    {kpis.length ? <View style={{ flexDirection: 'row', gap: 10, marginTop: -24, paddingHorizontal: vsp(12) }}>{kpis.slice(0, 3).map(k =>
      <View key={k.label} style={{ flex: 1, backgroundColor: C.surface, borderRadius: 18, borderWidth: 1, borderColor: C.line, padding: vsp(10) }}>
        <Text style={[T.tiny, { color: C.inkSoft }]} numberOfLines={1}>{k.label}</Text><Text style={{ color: C.ink, fontSize: vfs(16), fontWeight: '800' }} numberOfLines={1} adjustsFontSizeToFit>{k.value}</Text></View>)}</View> : null}
  </View>;
}

/** The step rail: named steps, the done ones in the warm gradient. */
export function StepRail({ steps, step }: { steps: string[]; step: number }) {
  return <View style={{ flexDirection: 'row', gap: 6, marginBottom: 10 }} accessibilityLabel={`Step ${step + 1} of ${steps.length}`}>{steps.map((s, k) =>
    <View key={s} style={{ flex: 1 }}>{k <= step ? <LinearGradient colors={WARM as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 0 }} style={{ height: 5, borderRadius: 3 }} /> : <View style={{ height: 5, borderRadius: 3, backgroundColor: C.line }} />}
      <Text style={[T.tiny, { marginTop: 5, textAlign: 'center', color: k <= step ? C.ink : C.inkSoft, fontWeight: '700' }]} numberOfLines={1}>{s}</Text></View>)}</View>;
}

/** The budget dial: the ring shows the amount against `max`; − and + move it by `step` rupees. The typed field stays under it. */
export function BudgetDial({ rupees, max, step = 50, min = 0, onChange, under }: { rupees: number; max: number; step?: number; min?: number; onChange: (n: number) => void; under?: string }) {
  const part = Math.max(0, Math.min(1, max > 0 ? rupees / max : 0)); const R = 100, L = 2 * Math.PI * R;
  const btn = (d: number, icon: 'minus' | 'plus', label: string) => <Pressable accessibilityRole="button" accessibilityLabel={label} hitSlop={8} onPress={() => onChange(Math.max(min, rupees + d))}
    style={{ width: 40, height: 40, borderRadius: 23, borderWidth: 1, borderColor: C.line, backgroundColor: C.surface, alignItems: 'center', justifyContent: 'center' }}><Icon name={icon as any} size={20} color={C.ink} /></Pressable>;
  return <View style={{ alignItems: 'center', marginBottom: 12 }}>
    <View style={{ width: 180, height: 180 }}>
      <Svg width={180} height={180} viewBox="0 0 250 250"><Defs><SG id="dial" x1="0" y1="0" x2="1" y2="1"><Stop offset="0" stopColor="#6a4dff" /><Stop offset="0.6" stopColor="#ff6a4d" /><Stop offset="1" stopColor="#ffb21e" /></SG></Defs>
        <Circle cx={125} cy={125} r={R} fill="none" stroke={C.line} strokeWidth={22} />
        <Circle cx={125} cy={125} r={R} fill="none" stroke="url(#dial)" strokeWidth={22} strokeLinecap="round" strokeDasharray={`${L * part} ${L}`} transform="rotate(-90 125 125)" /></Svg>
      <View style={{ position: 'absolute', left: 0, right: 0, top: 0, bottom: 0, alignItems: 'center', justifyContent: 'center' }} accessibilityLiveRegion="polite">
        <Text style={{ color: C.ink, fontSize: vfs(30), fontWeight: '800', letterSpacing: -1 }}>₹{num(rupees, 3)}</Text>
        {under ? <Text style={[T.small, { color: C.inkSoft }]}>{under}</Text> : null}</View>
    </View>
    <View style={{ flexDirection: 'row', gap: 12 }}>{btn(-step, 'minus', `Less, by ₹${step}`)}{btn(step, 'plus', `More, by ₹${step}`)}</View>
  </View>;
}

export type DockItem = { key: string; label: string; icon: string; route?: string; onPress?: () => void };
/** The floating dock: two items, the warm "new" button, two items. Shown only where Ads Manager is open. */
/** The dock with its new-ad button marked for the tour (TourSpot ads.new). */
export function CDock(p: { items: DockItem[]; on: string; onNew: () => void; newLabel?: string }) { return <TourSpot id="ads.new"><CDockIn {...p} /></TourSpot>; }
function CDockIn({ items, on, onNew, newLabel = 'New ad' }: { items: DockItem[]; on: string; onNew: () => void; newLabel?: string }) {
  const sky = useSkyline('glow');   // owner 19 Dec: icon-only OwnBar with the Ads icon set; the word stays the accessibility name
  if (sky) return <OwnBar sky={sky} make={{ label: newLabel, onPress: onNew, icon: 'plus' }} items={items.map(x => ({ key: `ads_${x.key}`, label: x.label, focused: x.key === on, onPress: x.onPress ?? (() => {}), icon: x.icon as any }))} />;
  const side = (xs: DockItem[]) => xs.map(x => <Pressable key={x.key} accessibilityRole="tab" accessibilityState={{ selected: x.key === on }} onPress={x.onPress} style={{ alignItems: 'center', minWidth: 56, paddingVertical: vsp(6) }}>
    <Icon name={x.icon as any} size={22} color={x.key === on ? C.ink : C.inkSoft} /><Text style={[T.tiny, { color: x.key === on ? C.ink : C.inkSoft, fontWeight: x.key === on ? '800' : '500' }]}>{x.label}</Text></Pressable>);
  return <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-around', backgroundColor: C.surface, borderRadius: 26, borderWidth: 1, borderColor: C.line, paddingHorizontal: vsp(6), height: 56, flex: 1,
    shadowColor: '#0e1838', shadowOpacity: 0.15, shadowRadius: 16, shadowOffset: { width: 0, height: 8 }, elevation: 6 }}>
    {side(items.slice(0, 2))}
    <Pressable accessibilityRole="button" accessibilityLabel={newLabel} onPress={onNew} style={{ marginTop: -30 }}>
      <LinearGradient colors={WARM as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={{ width: 48, height: 48, borderRadius: 20, alignItems: 'center', justifyContent: 'center' }}><Icon name="plus" size={28} color="#fff" /></LinearGradient></Pressable>
    {side(items.slice(2, 4))}
  </View>;
}
