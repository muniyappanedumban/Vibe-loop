/** RAJI in a panel beside the page on a computer. The same RAJI screen as everywhere; only its place is new. Phones never see it. */
import { runs } from '../lib/tourRoutes';
import { inkOn } from '../lib/contrast';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { linkInk } from '../lib/linkInk';
import { PanResponder, Pressable, Text, View, useWindowDimensions } from 'react-native';
import { NavigationContext } from '@react-navigation/native';
import { useDesk } from '../chat/WebDesk';
import { useSwitch, t as $t } from '../lib/config';
import { dotBottom, dotStop, sideNav, sideWidth, useBubbleUp, useDotAt, useRajiSide, useRoomFoot } from '../lib/rajiSide';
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
const REST_MS = 3500, TAB_W = 20;      // the slim tab stays inside the screen edge; pages keep 18 points free on each side
export function RajiDot({ navRef }: { navRef: any }) {
  const desk = useDesk(); const e = useSwitch('rajiEverywhere'), a = useSwitch('raji01'), b = useSwitch('rji'); const on = e && a && b; const talk = useSwitch('rajiTalk');
  const own = useStore(s => s.settings.aiEnabled); const [route, setRoute] = useState(''); const [menu, setMenu] = useState(false); const beside = useBubbleUp(x => x.up), foot = useRoomFoot(x => x.foot), up = dotBottom(route, foot, beside, useWindowDimensions().height);
  useEffect(() => { const f = () => { try { setRoute(navRef.getCurrentRoute()?.name || ''); } catch {} }; f(); return navRef.addListener?.('state', f); }, [navRef]);
  const right = beside ? 82 : S.md, bottom = up ?? 96, floor = route === 'ChatRoom' ? bottom : 24, win = useWindowDimensions(), put = useDotAt(), at = put.held || (!put.dx && !put.dy) ? put : dotStop(put.dx < 0 ? -win.width : 0, put.dy, right, bottom, win.width, win.height, floor), now = useRef({ right, bottom, floor, win, at }), from = useRef({ dx: 0, dy: 0 }); now.current = { right, bottom, floor, win, at };
  // A push moves it away from what lies under it; a tap still opens it (it moves only after 8 points).
  const pan = useMemo(() => PanResponder.create({ onMoveShouldSetPanResponder: (_, g) => Math.abs(g.dx) + Math.abs(g.dy) > 8, onMoveShouldSetPanResponderCapture: (_, g) => Math.abs(g.dx) + Math.abs(g.dy) > 8, onPanResponderTerminationRequest: () => false,
    onPanResponderGrant: () => { from.current = { dx: now.current.at.dx, dy: now.current.at.dy }; setMenu(false); }, onPanResponderMove: (_, g) => useDotAt.setState({ held: true, dx: from.current.dx + g.dx, dy: from.current.dy + g.dy }),
    onPanResponderRelease: (_, g) => { const n = now.current; useDotAt.setState({ held: false, ...dotStop(from.current.dx + g.dx, from.current.dy + g.dy, n.right, n.bottom, n.win.width, n.win.height, n.floor) }); } }), []);
  const low = at.dy < 200 - win.height / 2, onLeft = at.dx < 0;      // near the top the menu opens downward
  // 27 Dec design check: the full button covered buttons and fields on many pages (Send for review, Follow, a switch). It shows whole when a page
  // opens, then rests as a slim tab on the screen's edge, outside the page's side margin, until it is tapped, pushed or its menu is open.
  const [rest, setRest] = useState(false);
  useEffect(() => { setRest(false); if (menu || put.held) return; const t = setTimeout(() => setRest(true), REST_MS); return () => clearTimeout(t); }, [route, menu, put.held, put.dx, put.dy]);
  if (desk || !on || !own || !route || NO_DOT.has(route) || runs(route) || up === null) return null;
  const go = (r: string) => { setMenu(false); try { if (navRef.isReady()) navRef.navigate(r); } catch {} };
  const row = (label: string, r: string) => <Pressable key={r} accessibilityRole="button" accessibilityLabel={label} onPress={() => go(r)} style={{ minHeight: 44, paddingHorizontal: S.md, justifyContent: 'center' }}><Text style={[T.body, { color: C.ink }]}>{label}</Text></Pressable>;
  if (rest && !menu && !put.held) return <View {...pan.panHandlers} pointerEvents="box-none" style={{ position: 'absolute', right: 0, bottom, transform: [{ translateX: onLeft ? TAB_W - win.width : 0 }, { translateY: at.dy }] }}>
    <Pressable accessibilityRole="button" accessibilityLabel={$t('app.nav.raji', 'RAJI')} accessibilityHint={$t('app.components.RajiSide.move', 'You can push it to another place')} onPress={() => { setRest(false); setMenu(true); }} hitSlop={{ top: 8, bottom: 8, left: 12, right: 4 }}
      style={{ width: TAB_W, height: 56, [onLeft ? 'borderTopRightRadius' : 'borderTopLeftRadius']: 28, [onLeft ? 'borderBottomRightRadius' : 'borderBottomLeftRadius']: 28, backgroundColor: C.violet, opacity: 0.92, alignItems: 'center', justifyContent: 'center' }}><Icon name="spark" size={13} color={inkOn(C.violet)} /></Pressable>
  </View>;
  return <View {...pan.panHandlers} pointerEvents="box-none" style={{ position: 'absolute', right, bottom, transform: [{ translateX: at.dx }, { translateY: at.dy }], alignItems: 'flex-end' }}>
    {menu ? <View style={{ ...(onLeft || low ? { position: 'absolute', [onLeft ? 'left' : 'right']: 0, [low ? 'top' : 'bottom']: 54, minWidth: 220 } : null), backgroundColor: C.surface, borderRadius: R.md, borderWidth: 1, borderColor: C.line, marginBottom: S.xs }}>
      {row($t('app.components.RajiSide.ask', 'Ask RAJI'), 'RajiAsk')}
      {row($t('app.components.RajiSide.assistant', 'RAJI, your personal agent'), 'RjiAi')}
      {talk ? row($t('app.components.RajiSide.talk', 'Talk to RAJI'), 'RajiTalk') : null}
    </View> : null}
    <Pressable accessibilityRole="button" accessibilityLabel={$t('app.nav.raji', 'RAJI')} accessibilityHint={$t('app.components.RajiSide.move', 'You can push it to another place')} onPress={() => setMenu(m => !m)} hitSlop={8} style={{ width: 48, height: 48, borderRadius: 24, backgroundColor: C.violet, alignItems: 'center', justifyContent: 'center' }}><Icon name="spark" size={20} color={inkOn(C.violet)} /></Pressable>
  </View>;
}
