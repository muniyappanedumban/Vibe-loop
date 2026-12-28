// The doors of a creator or a business as tiles, two in a row (features.loopLook, OFF; owner 26 Dec, package step 60; newest pattern 27 Dec: whole tiles in our own colours, the sign at the top). Switch OFF: the list the page always drew (children).
import React from 'react';
import { Pressable, Text, useWindowDimensions, View } from 'react-native';
import { useSwitch } from '../lib/config';
import { S, T, vsp } from '../theme/tokens';
import { Icon, type IconName } from './Icon';

export const GROUNDS = ['#8FD3FF', '#FFD05C', '#B99CFF', '#8FDC6A', '#FF7AC2', '#FF8A5C', '#5FD6C3', '#D8B48A'], INK = '#14101C';      // the pattern's own; the dark ink reads on each of them (7:1 and more), the same in light, dark and glass
export type Door = { key: string; icon: IconName; title: string; sub?: string; open: () => void };
export function HubTiles({ doors, children }: { doors: Door[]; children: React.ReactElement }) {
  const { width, fontScale } = useWindowDimensions(); const on = useSwitch('loopLook'); if (!on) return children;
  const wide = fontScale > 1.3 || (width < 360 && doors.some(d => d.title.split(/\s+/).some(w => w.length > 11)));      // large letters, or a long word on a narrow phone (Tamil, Malayalam): one in a row, so no word is broken
  return <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.md }}>{doors.map((d, i) => <Pressable key={d.key} onPress={d.open} accessibilityRole="button" /* its title and note are its name: a label with a full stop between them failed the WCAG name check (vibeloop5, 27 Dec) */
    style={({ pressed }) => ({ flexGrow: 1, flexBasis: wide ? '100%' : '46%', minHeight: vsp(136), borderRadius: 28, padding: 14, justifyContent: 'space-between', gap: S.sm, backgroundColor: GROUNDS[i % GROUNDS.length], opacity: pressed ? 0.85 : 1 })}>
    <View style={{ alignSelf: 'flex-end' }}><Icon name={d.icon} size={30} color={INK} /></View>
    <View><Text style={[T.h3, { color: INK, fontWeight: '800' }]}>{d.title}</Text>{d.sub ? <Text style={[T.small, { color: INK }]}>{d.sub}</Text> : null}</View></Pressable>)}</View>;
}
