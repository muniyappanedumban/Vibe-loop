/** vibeloop6 19 Dec night (look boards 48/49/51, switch lookCompact OFF): the compact ride look for the order page.
 *  EtaPill sits on the map ("Arriving in N min"); DriverBar is the small driver card with a round chat button and a slot for
 *  vibeloop10's Share ride. Nothing new is fetched: both read the order the page already has. */
import React from 'react';
import { linkInk } from '../lib/linkInk';
import { Pressable, Text, View } from 'react-native';
import { Avatar } from '../components/UI';
import { Icon } from '../components/Icon';
import { t as $t } from '../lib/config';
import type { Order } from '../lib/lift';
import { C, LOOK, T } from '../theme/tokens';

export function etaMin(o: Order, now = Date.now()): number | null {
  const t: any = (o as any).times; const at = o.state === 'riding' ? t?.arrive?.about : o.state === 'booked' ? t?.here?.about : null;
  return typeof at === 'number' ? Math.max(1, Math.round((at - now) / 60_000)) : null;
}
export function EtaPill({ o }: { o: Order }) {
  const m = etaMin(o); if (m == null) return null;
  const words = o.state === 'riding' ? $t('app.lift.eta_end', 'There in {n} min') : $t('app.lift.eta_here', 'Arriving in {n} min');
  return <View accessibilityLiveRegion="polite" style={{ alignSelf: 'center', marginBottom: -18, zIndex: 2, backgroundColor: C.surface, borderRadius: 16, borderWidth: 1, borderColor: C.line, paddingHorizontal: 14, paddingVertical: 6, shadowColor: '#2F6BFF', shadowOpacity: LOOK.shadowOpacity, shadowRadius: 8, shadowOffset: { width: 0, height: 2 } }}>
    <Text style={[T.small, { color: linkInk(), fontWeight: '700', textAlign: 'center' }]}>{words.replace('{n}', String(m))}</Text></View>;
}
export function DriverBar({ o, onChat, share }: { o: Order; onChat?: () => void; share?: React.ReactNode }) {
  const d = o.driver; if (!d) return null; const v = d.vehicle;
  return <View style={{ backgroundColor: C.surface, borderRadius: LOOK.cardRadius, borderWidth: LOOK.border, borderColor: C.line, padding: LOOK.cardPad, gap: LOOK.rowGap, marginTop: LOOK.rowGap }}>
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10, minHeight: LOOK.listRow }}>
      <Avatar name={d.name} uri={d.avatar} size={44} />
      <View style={{ flex: 1, minWidth: 0 }}><View style={{ flexDirection: 'row', alignItems: 'center', gap: 4 }}><Text style={[T.body, { fontWeight: '700', flexShrink: 1 }]} numberOfLines={1}>{d.name}</Text>{d.stars != null ? <><Icon name="star" size={14} color={C.amber} /><Text style={[T.small, { color: C.amber }]} accessibilityLabel={`${d.stars.toFixed(1)} stars`}>{d.stars.toFixed(1)}</Text></> : null}</View>
        <Text style={[T.small, { color: C.inkSoft }]} numberOfLines={1}>{[v?.plate, [v?.colour, v?.name].filter(Boolean).join(' ')].filter(Boolean).join(', ')}</Text></View>
      {onChat ? <Pressable onPress={onChat} accessibilityRole="button" accessibilityLabel={$t('app.lift.chat', 'Chat')} hitSlop={6} style={{ width: LOOK.actionRow, height: LOOK.actionRow, borderRadius: LOOK.actionRow / 2, backgroundColor: C.violet, alignItems: 'center', justifyContent: 'center' }}><Icon name="chat" size={LOOK.icon - 4} color={C.white} /></Pressable> : null}
    </View>{share}</View>;
}

/** Parcel booking head (compact look): one soft card with the parcel mark and two short lines. */
export function ParcelHead() {
  return <View style={{ backgroundColor: C.violetSoft, borderRadius: LOOK.cardRadius, padding: LOOK.cardPad, marginBottom: LOOK.rowGap, flexDirection: 'row', alignItems: 'center', gap: 12 }}>
    <View style={{ width: 52, height: 52, borderRadius: 26, backgroundColor: C.surface, alignItems: 'center', justifyContent: 'center' }}><Icon name="gift" size={LOOK.icon} color={C.violet} /></View>
    <View style={{ flex: 1, minWidth: 0 }}><Text style={[T.body, { fontWeight: '700' }]}>{$t('app.lift.parcel_head', 'Fast and safe delivery')}</Text><Text style={[T.small, { color: C.inkSoft }]}>{$t('app.lift.parcel_head_sub', 'Somebody going that way brings it, with a code at both ends.')}</Text></View></View>;
}
