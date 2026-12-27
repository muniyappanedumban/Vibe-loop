/** RAJI in a panel beside the page on a computer. The same RAJI screen as everywhere; only its place is new. Phones never see it. */
import { runs } from '../lib/tourRoutes';
import { useCovers } from '../lib/cover';
import { inkOn } from '../lib/contrast';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { linkInk } from '../lib/linkInk';
import { PanResponder, Pressable, Text, View, useWindowDimensions } from 'react-native';
import { NavigationContext } from '@react-navigation/native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { useDesk } from '../chat/WebDesk';
import { useSwitch, t as $t } from '../lib/config';
import { DOT, dotBottom, dotStop, tabWidth, useSideFree, sideNav, sideWidth, useBubbleUp, useDotAt, useRajiSide, useRoomFoot } from '../lib/rajiSide';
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


/** RAJI from every module on a phone (owner 22 Dec): ONE slim tab at the side of all pages, opening Ask RAJI, the 24/7 assistant or Talk.
 *  Needs rajiEverywhere + raji01 + rji (admin, per person through rollouts) and the person's own AI switch. Hidden on RAJI's own pages and sign-in. */
const NO_DOT = new Set(['Onboarding', 'SignIn', 'AccountRecovery', 'RajiAsk', 'RjiAi', 'RajiTalk', 'LiveCamera', 'StatusCompose', 'StatusView']);
export function RajiDot({ navRef }: { navRef: any }) {
  const covered = useCovers(x => x.n > 0); const desk = useDesk(); const e = useSwitch('rajiEverywhere'), a = useSwitch('raji01'), b = useSwitch('rji'); const on = e && a && b; const talk = useSwitch('rajiTalk');
  const own = useStore(s => s.settings.aiEnabled); const tabW = tabWidth(useSideFree(x => x.free)); const [route, setRoute] = useState(''); const [menu, setMenu] = useState(false); const beside = useBubbleUp(x => x.up), foot = useRoomFoot(x => x.foot), up = dotBottom(route, foot, beside, useWindowDimensions().height);
  useEffect(() => { const f = () => { try { setRoute(navRef.getCurrentRoute()?.name || ''); } catch {} }; f(); return navRef.addListener?.('state', f); }, [navRef]);
  const ins = useSafeAreaInsets(), right = Math.max(ins.left, ins.right), bottom = up ?? 96, floor = route === 'ChatRoom' ? bottom : 96,      // never down on the bar with the tabs
     win = useWindowDimensions(), put = useDotAt(), at = put.held || (!put.dx && !put.dy) ? put : dotStop(put.dx < 0 ? -win.width : 0, put.dy, right, bottom, win.width, win.height, floor, tabW), now = useRef({ right, bottom, floor, win, at, tabW }), from = useRef({ dx: 0, dy: 0 }); now.current = { right, bottom, floor, win, at, tabW };
  // A push moves it up, down or to the other side; a tap still opens it (it moves only after 8 points).
  const pan = useMemo(() => PanResponder.create({ onMoveShouldSetPanResponder: (_, g) => Math.abs(g.dx) + Math.abs(g.dy) > 8, onMoveShouldSetPanResponderCapture: (_, g) => Math.abs(g.dx) + Math.abs(g.dy) > 8, onPanResponderTerminationRequest: () => false,
    onPanResponderGrant: () => { from.current = { dx: now.current.at.dx, dy: now.current.at.dy }; setMenu(false); }, onPanResponderMove: (_, g) => useDotAt.setState({ held: true, dx: from.current.dx + g.dx, dy: from.current.dy + g.dy }),
    onPanResponderRelease: (_, g) => { const n = now.current; useDotAt.setState({ held: false, ...dotStop(from.current.dx + g.dx, from.current.dy + g.dy, n.right, n.bottom, n.win.width, n.win.height, n.floor, n.tabW) }); } }), []);
  const low = at.dy < 200 - win.height / 2, onLeft = at.dx < 0;      // near the top the menu opens downward
  if (desk || !on || !own || !route || NO_DOT.has(route) || runs(route) || up === null || covered) return null;
  const go = (r: string) => { setMenu(false); try { if (navRef.isReady()) navRef.navigate(r); } catch {} };
  const row = (label: string, r: string | (() => void)) => <Pressable key={label} accessibilityRole="button" accessibilityLabel={label} onPress={() => { if (typeof r === 'string') go(r); else { setMenu(false); r(); } }} style={{ minHeight: 44, paddingHorizontal: S.md, justifyContent: 'center' }}><Text style={[T.body, { color: C.ink }]}>{label}</Text></Pressable>;
  return <View {...pan.panHandlers} pointerEvents="box-none" style={{ position: 'absolute', right, bottom, transform: [{ translateX: at.dx }, { translateY: at.dy }], alignItems: onLeft ? 'flex-start' : 'flex-end' }}>
    {menu ? <View style={{ ...(onLeft || low ? { position: 'absolute', [onLeft ? 'left' : 'right']: S.sm, [low ? 'top' : 'bottom']: DOT.h + 6, minWidth: 220 } : { marginRight: S.sm }), backgroundColor: C.surface, borderRadius: R.md, borderWidth: 1, borderColor: C.line, marginBottom: S.xs }}>
      {row($t('app.components.RajiSide.ask', 'Ask RAJI'), 'RajiAsk')}
      {row($t('app.components.RajiSide.assistant', 'RAJI, your personal agent'), 'RjiAi')}
      {talk ? row($t('app.components.RajiSide.talk', 'Talk to RAJI'), 'RajiTalk') : null}
      {row($t('app.components.RajiSide.other_side', 'Move to the other side'), () => useDotAt.setState({ held: false, ...dotStop(onLeft ? 0 : -win.width, at.dy, right, bottom, win.width, win.height, floor, tabW) }))}
    </View> : null}
    <Pressable accessibilityRole="button" accessibilityLabel={$t('app.nav.raji', 'RAJI')} accessibilityHint={$t('app.components.RajiSide.move', 'You can push it to another place')} accessibilityState={{ expanded: menu }} testID="raji-tab" onPress={() => setMenu(m => !m)} style={{ width: tabW, height: DOT.h, [onLeft ? 'borderTopRightRadius' : 'borderTopLeftRadius']: 10, [onLeft ? 'borderBottomRightRadius' : 'borderBottomLeftRadius']: 10, backgroundColor: C.violet, alignItems: 'center', justifyContent: 'center' }}><Icon name="spark" size={14} color={inkOn(C.violet)} /></Pressable>
  </View>;
}
