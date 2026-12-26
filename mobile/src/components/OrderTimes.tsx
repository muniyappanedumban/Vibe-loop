// Used by lifts, parcels and the shop, on the person's, the driver's and the store's pages: when it happens, and the order's number to copy. Nothing is drawn while the part is off (times is null).
import { vsp } from '../theme/tokens';
import { linkInk } from '../lib/linkInk';
import React, { useState } from 'react';
import { Pressable, Text, View, type StyleProp, type ViewStyle } from 'react-native';
import * as Clipboard from 'expo-clipboard';
import { C, S, T } from '../theme/tokens';
import { Card } from './UI';
import { t as $t } from '../lib/config';
import { clockTime, date } from '../lib/locale';
import { timeRows, type Times } from '../lib/orderTimes';

const when = (at: number) => (new Date(at).toDateString() === new Date().toDateString() ? clockTime(at) : `${date(at, { weekday: 'short', day: 'numeric', month: 'short' })}, ${clockTime(at)}`);
export function OrderTimes({ times, names, style }: { times: Times; names: Record<string, string>; style?: StyleProp<ViewStyle> }) {
  const rows = timeRows(times, names, when, $t); if (!rows.length) return null;
  return <Card style={style as ViewStyle}>{rows.map(r => <View key={r.key} accessible accessibilityLabel={[r.name, r.text, r.late].filter(Boolean).join(', ')} style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.md, paddingVertical: vsp(5) }}>
    <Text style={[T.body, { flex: 1 }]}>{r.name}</Text><View style={{ alignItems: 'flex-end' }}><Text style={[T.body, { fontWeight: r.done ? '700' : '500', color: C.ink }]}>{r.text}</Text>{r.late ? <Text style={[T.small, { color: C.danger }]}>{r.late}</Text> : null}</View></View>)}</Card>;
}
/** Press to copy. The number is also what our team asks for. */
export function OrderNumber({ number, style }: { number: string; style?: StyleProp<ViewStyle> }) {
  const [said, setSaid] = useState(false);
  const copy = async () => { try { await Clipboard.setStringAsync(number); setSaid(true); setTimeout(() => setSaid(false), 2000); } catch { /* the number stays readable */ } };
  return <Pressable accessibilityRole="button" accessibilityLabel={$t('app.times.copy_number', 'Copy the order number {n}').replace('{n}', number.split('').join(' '))} accessibilityLiveRegion="polite" onPress={copy} style={[{ minHeight: 44, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: S.md }, style]}>
    <Text selectable style={[T.body, { fontWeight: '700', letterSpacing: 1 }]}>{number}</Text><Text style={[T.small, { color: linkInk(), fontWeight: '700' }]}>{said ? $t('app.times.copied', 'Copied') : $t('app.times.copy', 'Copy')}</Text></Pressable>;
}
