// Add somebody to a group for a while (guestWindow, OFF; server: routes_groups.py): the group is gone for them when the time is over.
import React from 'react';
import { Text, View } from 'react-native';
import { t as $t, useSwitch } from '../lib/config';
import { S } from '../theme/tokens';
import { GUEST_TIMES } from './guestTimes';
import { CChip, ct } from './ui';

const K = 'app.chat.guestTime.';
export const useGuestOn = () => useSwitch('guestWindow');
export function GuestTime({ value, onChange }: { value: number | null; onChange: (m: number | null) => void }) {
  if (!useGuestOn()) return null;
  return <View style={{ marginBottom: S.sm }}><Text style={[ct.small, { marginBottom: S.sm }]}>{$t(K + 'how_long', 'For how long?')}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{GUEST_TIMES.map(([m, k, n]) => <CChip key={k} label={$t(K + k, n)} active={value === m} onPress={() => onChange(m)} />)}</View>
    {value ? <Text style={[ct.small, { marginTop: S.sm }]}>{$t(K + 'after', 'After that the group is gone for them, and everybody reads that their time ended.')}</Text> : null}</View>;
}
