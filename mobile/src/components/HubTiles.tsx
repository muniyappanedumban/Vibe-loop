// The doors of a creator or a business as tiles, two in a row (features.loopLook, OFF; owner 26 Dec, package step 60). Switch OFF: the list the page always drew (children).
import React from 'react';
import { PixelRatio, Pressable, Text, View } from 'react-native';
import { useSwitch } from '../lib/config';
import { C, S, T, vsp } from '../theme/tokens';
import { Icon, type IconName } from './Icon';

const GROUNDS = ['#2F6BFF', '#C93426', '#7A2CFF', '#0B7F75', '#B0186B', '#A34F00'];      // white signs stand on them with enough contrast
export type Door = { key: string; icon: IconName; title: string; sub?: string; open: () => void };
export function HubTiles({ doors, children }: { doors: Door[]; children: React.ReactElement }) {
  const on = useSwitch('loopLook'); if (!on) return children;
  const wide = PixelRatio.getFontScale() > 1.3;      // large letters: one in a row, so no word is broken
  return <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{doors.map((d, i) => <Pressable key={d.key} onPress={d.open} accessibilityRole="button" accessibilityLabel={d.sub ? `${d.title}. ${d.sub}` : d.title}
    style={{ flexGrow: 1, flexBasis: wide ? '100%' : '46%', minHeight: vsp(118), borderRadius: 24, padding: S.md, gap: S.sm, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line }}>
    <View style={{ width: 42, height: 42, borderRadius: 14, alignItems: 'center', justifyContent: 'center', backgroundColor: GROUNDS[i % GROUNDS.length] }}><Icon name={d.icon} size={21} color="#FFFFFF" /></View>
    <Text style={[T.body, { fontWeight: '700' }]}>{d.title}</Text>{d.sub ? <Text style={T.small}>{d.sub}</Text> : null}</Pressable>)}</View>;
}
