// The order on top of a game (owner 16 Dec; switch shopGames, OFF): it is never hidden, one tap opens it, and the game can be left at any time.
// Nothing can be won or paid here: these are the games of the games section, without its competitions and rewards.
import React, { useEffect, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { SafeAreaInsetsContext, useSafeAreaInsets } from 'react-native-safe-area-context';
import { create } from 'zustand';
import { Icon } from '../components/Icon';
import { useSession } from '../lib/api';
import { t as $t } from '../lib/config';
import { C, S, T } from '../theme/tokens';
import { shop } from './api';
import { stepWord } from './rules';
import type { Order } from './types';
import { lookEvery, waitingPart } from './waitRules';

/** The order a person is waiting for while playing, and whose account it is. Gone when the app closes. */
export const useWaiting = create<{ order: Order | null; of: string | null }>()(() => ({ order: null, of: null }));
export const waitFor = (order: Order) => useWaiting.setState({ order, of: useSession.getState().activeId });
export const useIsWaiting = (): boolean => { const me = useSession(s => s.activeId); return useWaiting(s => !!s.order && s.of === me); };

function Strip() {
  const nav = useNavigation<any>(), ins = useSafeAreaInsets(), o = useWaiting(s => s.order)!, p = waitingPart(o), [late, setLate] = useState(false);
  useEffect(() => { if (!p) return; let live = true; const look = () => shop.order(o.id).then(x => { if (live) { setLate(false); useWaiting.setState(s => (s.order?.id === x.id ? { order: x } : s)); } }).catch(() => { if (live) setLate(true); });
    const t = setInterval(look, lookEvery(p)); look(); return () => { live = false; clearInterval(t); }; }, [o.id, p?.state]);
  const far = p?.driver && p.state === 'picked_up', say = !p ? $t('app.shop.wait_over', 'Look at your order: something is new') : far ? (p.driver!.minutes == null ? $t('app.shop.driver', '{n} is bringing it').replace('{n}', p.driver!.name) : $t('app.shop.driver_m', '{n} is bringing it, about {m} minutes').replace('{n}', p.driver!.name).replace('{m}', String(p.driver!.minutes))) : stepWord({ state: p.state, at: 1 }, $t, !!p.collect);
  const open = () => { const id = o.id; if (!p) useWaiting.setState({ order: null, of: null }); nav.navigate('ShopOrder', { id }); };
  return <Pressable onPress={open} accessibilityRole="button" accessibilityLiveRegion="polite" accessibilityLabel={`${$t('app.shop.order', 'Order')} ${o.number}. ${say}. ${$t('app.shop.wait_open', 'Open my order')}`}
    style={{ paddingTop: ins.top + S.sm, paddingBottom: S.sm, paddingHorizontal: S.lg, flexDirection: 'row', alignItems: 'center', gap: S.md, minHeight: 56, backgroundColor: C.surface, borderBottomWidth: p ? 1 : 3, borderColor: p ? C.line : C.violet }}>
    <Icon name={far ? 'pin' : 'archive'} size={20} color={C.violet} /><View style={{ flex: 1 }}><Text style={[T.body, { fontWeight: '700' }]} numberOfLines={2}>{say}</Text>
      <Text style={T.small} numberOfLines={1}>{[p?.store.name ?? o.parts[0]?.store.name, o.number, late ? $t('app.shop.wait_late', 'no connection, shown as it was') : ''].filter(Boolean).join(', ')}</Text></View><Icon name="chevron" size={18} color={C.inkSoft} /></Pressable>;
}

/** Around a game or the list of games: the strip on top while somebody waits for an order, else nothing at all. */
export function OrderOnTop({ children }: { children: React.ReactNode }) {
  const on = useIsWaiting(), ins = useSafeAreaInsets();
  if (!on) return <>{children}</>;
  return <View style={{ flex: 1, backgroundColor: C.bg }}><Strip /><SafeAreaInsetsContext.Provider value={{ ...ins, top: 0 }}><View style={{ flex: 1 }}>{children}</View></SafeAreaInsetsContext.Provider></View>;
}
