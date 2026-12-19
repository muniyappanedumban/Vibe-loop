// RAJI 1.0 (owner 15 Dec): on a computer, RAJI sits at the foot of the left rail in Glow and Hush, like a desktop chat app.
// Shown only while both RAJI switches (raji01 and rji) are on; opens the existing RajiAsk screen. Nothing new on phones.
import { vfs, vsp } from '../theme/tokens';
import React from 'react';
import { View, Text, Pressable, StyleSheet } from 'react-native';
import { C } from '../theme/tokens';
import { liveSheet } from '../theme/liveSheet';
import { Icon } from './Icon';
import { useRajiHere } from '../lib/rajiHere';
import { useSwitch, t as $t } from '../lib/config';
import { useDesk } from '../chat/WebDesk';
import { useRajiSide } from '../lib/rajiSide';

export const rajiRailShown = (a: boolean, b: boolean) => a && b;

export function RajiRailItem({ navigation }: { navigation: any }) {
  const a = useSwitch('raji01'), b = useSwitch('rji'); const desk = useDesk(); const toggle = useRajiSide(s => s.toggle);   // on a computer: the panel beside the page
  const here = useRajiHere();
  if (!rajiRailShown(a, b)) return null; if (!here) return null;
  const label = $t('app.nav.raji', 'RAJI');
  return (<View style={st.foot}>
    <Pressable accessibilityRole="button" accessibilityLabel={label} onPress={() => desk ? toggle() : (navigation.getParent?.()?.getParent?.() ?? navigation.getParent?.() ?? navigation).navigate('RajiAsk')} style={st.item}>
      <Icon name="spark" size={22} color={C.violet} />
      <Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} style={st.label}>{label}</Text>
    </Pressable></View>);
}

const st = liveSheet(() => StyleSheet.create({
  foot: { marginTop: 'auto', paddingBottom: vsp(16) },
  item: { width: 64, minHeight: 56, borderRadius: 14, alignItems: 'center', justifyContent: 'center', gap: 2 },
  label: { fontSize: vfs(11), fontWeight: '700', color: C.violet },
}));
