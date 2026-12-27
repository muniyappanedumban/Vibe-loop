/** RAJI in a panel beside the page on a computer. The same RAJI screen as everywhere; only its place is new. Phones never see it. */
import { runs } from '../lib/tourRoutes';
import { inkOn } from '../lib/contrast';
import React, { useEffect, useMemo, useState } from 'react';
import { linkInk } from '../lib/linkInk';
import { Pressable, Text, View, useWindowDimensions } from 'react-native';
import { NavigationContext } from '@react-navigation/native';
import { useDesk } from '../chat/WebDesk';
import { useSwitch, t as $t } from '../lib/config';
import { dotBottom, sideNav, sideWidth, useBubbleUp, useRajiSide, useRoomFoot } from '../lib/rajiSide';
import { RajiAsk } from '../screens/RajiAsk';
import { C, R, S, T } from '../theme/tokens';
import { useStore } from '../store/useStore';
import { Icon } from './Icon';

export function RajiSide({ navRef }: { navRef: any }) {
  const { open, size, close, resize } = useRajiSide(); const desk = useDesk(); const { width } = useWindowDimensions(); const a = useSwitch('raji01'), b = useSwitch('rji');
  const nav = useMemo(() => sideNav(navRef, close), [navRef, close]);
  if (!open || !desk || !a || !b) return null;
  const item = (label: string, on: () => void) => <Pressable accessibilityRole="button" accessibilityLabel={label} onPress={on} style={{ minHeight: 40, paddingHorizontal: S.sm, justifyContent: 'center' }}><Text style={[T.small, { color: linkInk(), fontWeight: '700' }]}>{label}</Text></Pressable>;
  return <View style={{ width: sideWidth(size, width), borderLeftWidth: 1, borderLeftColor: C.line, backgroundColor: C.bg }} accessibilityLabel={$t('app.nav.raji', 'RAJI')}>
    <View style={{ flexDirection: 'row', justifyContent: 'flex-end', gap: S.xs, paddingHorizontal: S.sm, paddingTop: S.xs }}>
      {item(size === 'side' ? $t('app.components.RajiSide.wider', 'Wider') : $t('app.components.RajiSide.narrower', 'Narrower'), resize)}
      {item($t('app.components.RajiSide.full', 'Full page'), () => { close(); nav.navigate('RajiAsk'); })}
      {item($t('app.components.RajiSide.close', 'Close'), close)}
    </View>
    <View style={{ flex: 1 }}><NavigationContext.Provider value={nav}><RajiAsk navigation={nav} route={{ key: 'raji-side', name: 'RajiAsk', params: {} }} /></NavigationContext.Provider></View>
  </View>;
}


/** RAJI from every module on a phone (owner 22 Dec): ONE small button over all pages, opening Ask RAJI, the 24/7 assistant or Talk.
 *  Needs rajiEverywhere + raji01 + rji (admin, per person through rollouts) and the person's own AI switch. Hidden on RAJI's own pages and sign-in. */
const NO_DOT = new Set(['Onboarding', 'SignIn', 'AccountRecovery', 'RajiAsk', 'RjiAi', 'RajiTalk']);
export function RajiDot({ navRef }: { navRef: any }) {
  const desk = useDesk(); const e = useSwitch('rajiEverywhere'), a = useSwitch('raji01'), b = useSwitch('rji'); const on = e && a && b; const talk = useSwitch('rajiTalk');
  const own = useStore(s => s.settings.aiEnabled); const [route, setRoute] = useState(''); const [menu, setMenu] = useState(false); const beside = useBubbleUp(x => x.up), foot = useRoomFoot(x => x.foot), up = dotBottom(route, foot, beside, useWindowDimensions().height);
  useEffect(() => { const f = () => { try { setRoute(navRef.getCurrentRoute()?.name || ''); } catch {} }; f(); return navRef.addListener?.('state', f); }, [navRef]);
  if (desk || !on || !own || !route || NO_DOT.has(route) || runs(route) || up === null) return null;
  const go = (r: string) => { setMenu(false); try { if (navRef.isReady()) navRef.navigate(r); } catch {} };
  const row = (label: string, r: string) => <Pressable key={r} accessibilityRole="button" accessibilityLabel={label} onPress={() => go(r)} style={{ minHeight: 44, paddingHorizontal: S.md, justifyContent: 'center' }}><Text style={[T.body, { color: C.ink }]}>{label}</Text></Pressable>;
  return <View pointerEvents="box-none" style={{ position: 'absolute', right: beside ? 82 : S.md, bottom: up, alignItems: 'flex-end' }}>
    {menu ? <View style={{ backgroundColor: C.surface, borderRadius: R.md, borderWidth: 1, borderColor: C.line, marginBottom: S.xs }}>
      {row($t('app.components.RajiSide.ask', 'Ask RAJI'), 'RajiAsk')}
      {row($t('app.components.RajiSide.assistant', 'RAJI, your personal agent'), 'RjiAi')}
      {talk ? row($t('app.components.RajiSide.talk', 'Talk to RAJI'), 'RajiTalk') : null}
    </View> : null}
    <Pressable accessibilityRole="button" accessibilityLabel={$t('app.nav.raji', 'RAJI')} onPress={() => setMenu(m => !m)} hitSlop={8} style={{ width: 48, height: 48, borderRadius: 24, backgroundColor: C.violet, alignItems: 'center', justifyContent: 'center' }}><Icon name="spark" size={20} color={inkOn(C.violet)} /></Pressable>
  </View>;
}
