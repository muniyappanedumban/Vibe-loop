// From a trip, the Travel page or a ride rota into lifts and parcels (lift, liftParcels; OFF). Nothing is drawn while they are off.
import { useNavigation } from '@react-navigation/native';
import React from 'react';
import { View } from 'react-native';
import { Btn } from '../components/UI';
import { t as $t, useSwitch } from '../lib/config';
import type { Place } from '../lib/lift';
import { S } from '../theme/tokens';

export function LiftDoor({ from, to, parcel = true }: { from?: Place | null; to?: Place | null; parcel?: boolean }) {
  const nav = useNavigation<any>(), on = useSwitch('lift'), send = useSwitch('liftParcels'); if (!on) return null; const p = { ...(from ? { from } : null), ...(to ? { to } : null) };
  return <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginVertical: S.md }}><Btn small kind="ghost" icon="pin" title={$t('app.lift.door_find', 'Find a lift')} onPress={() => nav.navigate('LiftFind', p)} />
    {parcel && send ? <Btn small kind="ghost" icon="gift" title={$t('app.lift.parcel.title', 'Send a parcel')} onPress={() => nav.navigate('LiftParcel', p)} /> : null}</View>;
}
