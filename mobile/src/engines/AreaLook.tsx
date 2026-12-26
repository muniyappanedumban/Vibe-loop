// The area screens (features.areaScreens, OFF; package step 65): each part of life has its own first view instead of only a list. These are heads for the pages the app
// already has (My Day, Jobs, Pet Corner, Local groups, Safety centre); data, addresses and rules stay theirs, and nothing is sent or stored from here.
import React, { useMemo, useRef, useState } from 'react';
import { Animated, Linking, PanResponder, Pressable, Text, View } from 'react-native';
import Svg, { Circle } from 'react-native-svg';
import { Btn, Card } from '../components/UI';
import { Icon, type IconName } from '../components/Icon';
import { t as $t } from '../lib/config';
import { num } from '../lib/locale';
import { useReduceMotion } from '../lib/motion';
import { DUR } from '../theme/motionTokens';
import { C, S, T, vfs } from '../theme/tokens';
import { LoopPrint } from './LoopPrint';
import { ringsOf, swipeOf, topOf, wholeOf, type RingKey } from './areaRules';

const K = 'app.engines.AreaLook.';
const RING: Record<RingKey, { tint: string; icon: IconName; to: string; name: () => string }> = {
  steps: { tint: '#2F6BFF', icon: 'bolt', to: 'MyDayMove', name: () => $t(K + 'steps', 'Steps') }, minutes: { tint: '#A06BFF', icon: 'flame', to: 'MyDayActivity', name: () => $t(K + 'minutes', 'Minutes moved') },
  water: { tint: '#23A6F0', icon: 'heart', to: 'MyDayFood', name: () => $t(K + 'water', 'Glasses of water') }, meals: { tint: '#FF9A3D', icon: 'book', to: 'MyDayFood', name: () => $t(K + 'meals', 'Meals noted') } };
/** My Day: up to four rings in one, all from what the person noted on this phone. A tap opens the page where it is noted. */
export function DayRings({ totals, open, onOpen }: { totals: Partial<Record<RingKey, number>>; open: RingKey[]; onOpen: (route: string) => void }) {
  const r = ringsOf(totals, open); if (!r.length) return null; const all = wholeOf(r);
  return <Card style={{ marginBottom: S.md, alignItems: 'center' }}>
    <View style={{ width: 220, height: 220, alignItems: 'center', justifyContent: 'center' }} accessible accessibilityRole="image" accessibilityLabel={`${$t(K + 'day', 'Your day')}: ${all}%`}>
      <Svg width={220} height={220} viewBox="0 0 300 300" style={{ position: 'absolute', transform: [{ rotate: '-90deg' }] }}>{r.map((x, i) => { const R = 134 - i * 27, L = 2 * Math.PI * R; return <React.Fragment key={x.key}><Circle cx={150} cy={150} r={R} fill="none" stroke={RING[x.key].tint} strokeOpacity={0.18} strokeWidth={20} />
        {x.part > 0 ? <Circle cx={150} cy={150} r={R} fill="none" stroke={RING[x.key].tint} strokeWidth={20} strokeLinecap="round" strokeDasharray={`${L * x.part} ${L}`} /> : null}</React.Fragment>; })}</Svg>
      <Text style={{ fontSize: vfs(26), fontWeight: '800', color: C.ink }}>{all}%</Text></View>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.md, alignSelf: 'stretch' }}>{r.map(x => <Pressable key={x.key} onPress={() => onOpen(RING[x.key].to)} accessibilityRole="button" accessibilityLabel={`${RING[x.key].name()}: ${num(x.have, 0)}`} style={{ flexGrow: 1, flexBasis: '45%', minHeight: 56, flexDirection: 'row', alignItems: 'center', gap: S.sm }}>
      <View style={{ width: 36, height: 36, borderRadius: 18, backgroundColor: RING[x.key].tint, alignItems: 'center', justifyContent: 'center' }}><Icon name={RING[x.key].icon} size={18} color="#FFFFFF" /></View>
      <View style={{ flex: 1 }}><Text style={T.h3}>{num(x.have, 0)}</Text><Text style={T.small}>{RING[x.key].name()}</Text></View></Pressable>)}</View>
    <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'soft', 'The rings are a soft mark, not a doctor’s advice.')}</Text></Card>;
}

const LINES: [string, () => string][] = [['112', () => $t(K + 'n112', 'Any danger')], ['108', () => $t(K + 'n108', 'Ambulance')], ['1930', () => $t(K + 'n1930', 'Money taken online')], ['1098', () => $t(K + 'n1098', 'A child in danger')], ['181', () => $t(K + 'n181', 'Women helpline')]];
/** Safety centre: one round button to the help page (there it is held for 3 seconds) and the numbers of India as phone links. */
export function HelpHead({ help, onHelp }: { help: boolean; onHelp: () => void }) {
  return <View style={{ marginBottom: S.md }}>
    {help ? <View style={{ alignItems: 'center', marginBottom: S.md }}><Pressable onPress={onHelp} accessibilityRole="button" accessibilityLabel={$t(K + 'help_label', 'Open help in danger')} style={{ width: 168, height: 168, borderRadius: 84, borderWidth: 10, borderColor: '#F7C6CB', backgroundColor: '#C81E3A', alignItems: 'center', justifyContent: 'center' }}>
      <Icon name="shield" size={40} color="#FFFFFF" /><Text style={{ color: '#FFFFFF', fontSize: vfs(22), fontWeight: '800', marginTop: 4 }}>{$t(K + 'help', 'Help')}</Text></Pressable>
      <Text style={[T.body, { textAlign: 'center', marginTop: S.sm }]}>{$t(K + 'help_line', 'Tells the people you trust and our team. It does not call 112.')}</Text></View> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{LINES.map(([n, w]) => <Pressable key={n} onPress={() => { Linking.openURL(`tel:${n}`).catch(() => {}); }} accessibilityRole="link" accessibilityLabel={`${$t(K + 'call', 'Call')} ${n}. ${w()}`} style={{ flexGrow: 1, flexBasis: '30%', minHeight: 72 }}>
      <Card style={{ flex: 1, justifyContent: 'center' }}><Text style={T.h2}>{n}</Text><Text style={T.small}>{w()}</Text></Card></Pressable>)}</View></View>;
}

export type JobCard = { id: string; title: string; who: string; where: string; pay: string; tags: string[] };
/** Jobs, one card at a time: to the right (or the button) opens the job, to the left puts it aside until the page is opened again. Nothing is told to the employer. */
export function JobStack({ jobs, onOpen, onList }: { jobs: JobCard[]; onOpen: (id: string) => void; onList: () => void }) {
  const [aside, setAside] = useState<string[]>([]), { top, left } = topOf(jobs, aside), x = useRef(new Animated.Value(0)).current, calm = useReduceMotion(), now = useRef({ top, onOpen }); now.current = { top, onOpen };
  const act = (w: 'open' | 'aside') => { const j = now.current.top; if (!j) return; const done = () => { x.setValue(0); if (w === 'aside') setAside(a => [...a, j.id]); }; if (w === 'open') { x.setValue(0); now.current.onOpen(j.id); } else if (calm) done(); else Animated.timing(x, { toValue: -500, duration: DUR.quick, useNativeDriver: false }).start(done); };
  const pan = useMemo(() => PanResponder.create({ onMoveShouldSetPanResponder: (_, g) => Math.abs(g.dx) > 12 && Math.abs(g.dx) > Math.abs(g.dy) * 1.5, onPanResponderMove: (_, g) => x.setValue(g.dx),
    onPanResponderRelease: (_, g) => { const w = swipeOf(g.dx); if (w) act(w); else Animated.timing(x, { toValue: 0, duration: DUR.quick, useNativeDriver: false }).start(); }, onPanResponderTerminate: () => x.setValue(0) }), []);      // eslint-disable-line react-hooks/exhaustive-deps
  if (!top) return <Card style={{ marginBottom: S.md }}><Text style={T.body} accessibilityLiveRegion="polite">{$t(K + 'jobs_end', 'You have seen these jobs.')}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}><Btn small title={$t(K + 'jobs_again', 'Look again')} onPress={() => setAside([])} /><Btn small kind="ghost" title={$t(K + 'jobs_list', 'Show all as a list')} onPress={onList} /></View></Card>;
  return <View style={{ marginBottom: S.md }}>
    <Animated.View {...pan.panHandlers} style={{ ...({ userSelect: 'none' } as object), transform: [{ translateX: x }, { rotate: x.interpolate({ inputRange: [-500, 500], outputRange: ['-14deg', '14deg'] }) }] }}>
      <Card style={{ overflow: 'hidden', padding: 0 }}><View style={{ height: 130 }}><LoopPrint who={top.who || top.title} cols={9} rows={4} /></View>
        <View style={{ padding: S.md, gap: 4 }} accessible accessibilityLiveRegion="polite"><Text style={T.small}>{[top.who, top.where].filter(Boolean).join(', ')}</Text><Text style={T.h2}>{top.title}</Text><Text style={T.h3}>{top.pay}</Text>{top.tags.length ? <Text style={T.small}>{top.tags.join(', ')}</Text> : null}</View></Card></Animated.View>
    <View style={{ flexDirection: 'row', gap: S.sm, marginTop: S.sm }}><Btn kind="ghost" icon="close" title={$t(K + 'not_me', 'Not for me')} style={{ flex: 1 }} onPress={() => act('aside')} /><Btn icon="check" title={$t(K + 'more', 'Tell me more')} style={{ flex: 1 }} onPress={() => act('open')} /></View>
    <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginTop: S.sm }}><Text style={T.small}>{$t(K + 'left', '{n} here').replace('{n}', String(left))}</Text><Btn small kind="ghost" title={$t(K + 'jobs_list', 'Show all as a list')} onPress={onList} /></View>
    <Text style={T.small}>{$t(K + 'never_pay', 'A job never asks you for money. If it does, report it.')}</Text></View>;
}

/** A wide card with the print of its name behind it: a local group, or the person's own pet. */
export function PrintCard({ who, title, line, picture, onPress }: { who: string; title: string; line: string; picture?: React.ReactNode; onPress: () => void }) {
  return <Pressable onPress={onPress} accessibilityRole="button" accessibilityLabel={`${title}. ${line}`} style={{ borderRadius: 24, overflow: 'hidden', marginBottom: S.sm, minHeight: 120, justifyContent: 'flex-end', backgroundColor: '#101B3D' }}>
    <LoopPrint who={who} cols={12} rows={5} />{picture ? <View style={{ alignItems: 'center', paddingTop: S.md }}>{picture}</View> : null}
    <View style={{ backgroundColor: 'rgba(9,14,33,.78)', paddingHorizontal: S.md, paddingVertical: S.sm }}><Text style={{ color: '#FFFFFF', fontSize: vfs(20), fontWeight: '800' }}>{title}</Text><Text style={{ color: '#FFFFFF', fontSize: vfs(14) }}>{line}</Text></View></Pressable>;
}
