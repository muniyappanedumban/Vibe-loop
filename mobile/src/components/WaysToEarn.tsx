// "Earn with LoopVib": one account, one kind of work or several (package page partner.tsx). On the Work tab and on Earn. Each row opens a page that is already there and has its
// own switch; with none on, nothing is drawn. The look with the ring comes with loopLook, else the ordinary rows. Shares and prices stand on those pages, never here.
import React from 'react';
import { Pressable, Text, View } from 'react-native';
import Svg, { Circle } from 'react-native-svg';
import { t as $t, useConfig, useSwitch } from '../lib/config';
import { sectionOn } from '../lib/sectionSwitches';
import { waysFor, type Way } from '../lib/waysToEarn';
import { C, S, T, vfs, vsp } from '../theme/tokens';
import { Icon } from './Icon';
import { Card, Row } from './UI';

const K = 'app.components.WaysToEarn.';
const words = (id: Way['id']): [string, string] => (({
  store: [$t(K + 'store', 'Shop or kitchen'), $t(K + 'store_sub', 'Sell products or food from your place')],
  driver: [$t(K + 'driver', 'Driver'), $t(K + 'driver_sub', 'Bring orders and parcels to people')],
  lift: [$t(K + 'lift', 'Lifts'), $t(K + 'lift_sub', 'Take people who go your way')],
  helper: [$t(K + 'helper', 'Helper, cook or guide'), $t(K + 'helper_sub', 'Work by the hour in homes and in your town')],
  creator: [$t(K + 'creator', 'Creator'), $t(K + 'creator_sub', 'Earn with what you make')],
} as Partial<Record<Way['id'], [string, string]>>)[id] ?? ['', '']);

export function WaysToEarn({ navigation, not = [], title = true }: { navigation: any; not?: Way['id'][]; title?: boolean }) {
  const features = useConfig(s => s.cfg.features) as any, look = useSwitch('loopLook'); const list = waysFor(features, r => sectionOn(r, features), not); if (!list.length) return null;
  return <View style={{ gap: look ? 14 : S.sm, marginBottom: S.md }}>
    {title ? <View style={{ gap: 4 }}><Text style={T.h3} accessibilityRole="header">{$t(K + 'title', 'Earn with LoopVib')}</Text><Text style={T.small}>{$t(K + 'one_account', 'One account. Take one kind of work or several.')}</Text></View> : null}
    {look ? list.map(w => { const [name, sub] = words(w.id); return <Pressable key={w.id} onPress={() => navigation.navigate(w.route)} accessibilityRole="button" accessibilityLabel={`${name}. ${sub}`} style={({ pressed }) => ({ flexDirection: 'row', alignItems: 'center', gap: 14, minHeight: vsp(90), padding: 14, borderRadius: 28, backgroundColor: C.surface, opacity: pressed ? 0.85 : 1 })}>
        <View style={{ width: 62, height: 62, alignItems: 'center', justifyContent: 'center' }}><Svg width={62} height={62} style={{ position: 'absolute' }} pointerEvents="none"><Circle cx={31} cy={31} r={27.5} fill="none" stroke={C.line} strokeWidth={7} /><Circle cx={31} cy={31} r={27.5} fill="none" stroke={C.violet} strokeWidth={7} strokeLinecap="round" strokeDasharray="138 173" rotation={-90} originX={31} originY={31} /></Svg><Icon name={w.icon} size={24} color={C.ink} /></View>
        <View style={{ flex: 1, minWidth: 0 }}><Text style={{ color: C.ink, fontSize: vfs(20), fontWeight: '800' }}>{name}</Text><Text style={T.small}>{sub}</Text></View><Icon name="chevron" size={20} color={C.ink} /></Pressable>; })
      : <Card>{list.map(w => { const [name, sub] = words(w.id); return <Row key={w.id} icon={w.icon} title={name} sub={sub} onPress={() => navigation.navigate(w.route)} />; })}</Card>}
  </View>;
}
