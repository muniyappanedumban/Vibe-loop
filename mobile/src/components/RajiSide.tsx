/** RAJI in a panel beside the page on a computer. The same RAJI screen as everywhere; only its place is new. Phones never see it. */
import React, { useMemo } from 'react';
import { Pressable, Text, View, useWindowDimensions } from 'react-native';
import { NavigationContext } from '@react-navigation/native';
import { useDesk } from '../chat/WebDesk';
import { useSwitch, t as $t } from '../lib/config';
import { sideNav, sideWidth, useRajiSide } from '../lib/rajiSide';
import { RajiAsk } from '../screens/RajiAsk';
import { C, S, T } from '../theme/tokens';

export function RajiSide({ navRef }: { navRef: any }) {
  const { open, size, close, resize } = useRajiSide(); const desk = useDesk(); const { width } = useWindowDimensions(); const a = useSwitch('raji01'), b = useSwitch('rji');
  const nav = useMemo(() => sideNav(navRef, close), [navRef, close]);
  if (!open || !desk || !a || !b) return null;
  const item = (label: string, on: () => void) => <Pressable accessibilityRole="button" accessibilityLabel={label} onPress={on} style={{ minHeight: 40, paddingHorizontal: S.sm, justifyContent: 'center' }}><Text style={[T.small, { color: C.violet, fontWeight: '700' }]}>{label}</Text></Pressable>;
  return <View style={{ width: sideWidth(size, width), borderLeftWidth: 1, borderLeftColor: C.line, backgroundColor: C.bg }} accessibilityLabel={$t('app.nav.raji', 'RAJI')}>
    <View style={{ flexDirection: 'row', justifyContent: 'flex-end', gap: S.xs, paddingHorizontal: S.sm, paddingTop: S.xs }}>
      {item(size === 'side' ? $t('app.components.RajiSide.wider', 'Wider') : $t('app.components.RajiSide.narrower', 'Narrower'), resize)}
      {item($t('app.components.RajiSide.full', 'Full page'), () => { close(); nav.navigate('RajiAsk'); })}
      {item($t('app.components.RajiSide.close', 'Close'), close)}
    </View>
    <View style={{ flex: 1 }}><NavigationContext.Provider value={nav}><RajiAsk navigation={nav} route={{ key: 'raji-side', name: 'RajiAsk', params: {} }} /></NavigationContext.Provider></View>
  </View>;
}
