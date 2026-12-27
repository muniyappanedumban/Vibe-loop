// Catering home: caterers and event planners, the events people book, cuisines, my bookings, saved providers; the Shop's food inside.
import React from 'react';
import { ScrollView, Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Chip, Header, LoadState, Row, Screen } from '../components/UI';
import { Card } from '../components/CompactCard';
import { t as $t, useSwitch } from '../lib/config';
import { useLoad, wrap } from '../screens/shop/bits';
import { api, K, useCateringOn, useParts } from './kit';
import { DONE_STATES, kindWord, stateWord, type Kind } from './rules';

export function CateringHome({ navigation }: any) {
  const on = useCateringOn(); const parts = useParts(); const raji = useSwitch('rji');
  const first = useLoad(() => api.start(), [on]); const st = first.d;
  const mine = useLoad(() => api.bookings('mine'), [on]);
  const title = $t(K + 'title', 'Food, Catering & Events');
  if (!on) return <Screen><Header title={title} /><LoadState empty={$t(K + 'off', 'Catering and event bookings aren’t open here yet.')} /></Screen>;
  if (!st) return <Screen><Header title={title} />{first.state}</Screen>;
  const kinds: { id: Kind; name: string }[] = (st.kinds?.length ? st.kinds : [{ id: 'catering', name: kindWord('catering', $t) }]) as any;
  const open = (kind: Kind, more?: object) => navigation.navigate('CateringFind', { kind, ...more });
  const live = (mine.d?.rows ?? []).filter(b => !DONE_STATES.has(b.state));
  return <Screen onRefresh={() => Promise.all([first.load(), mine.load()])}><Header title={title} sub={$t(K + 'sub', 'Caterers and event planners for your functions, big and small')} />
    <View style={wrap}>{kinds.map(k => <Card key={k.id} style={{ flex: 1, minWidth: 140 }} onPress={() => open(k.id)}><Text style={T.h3}>{k.id === 'event_plan' ? $t(K + 'tile_planners', 'Event Planners') : $t(K + 'tile_catering', 'Catering')}</Text>
      <Text style={T.small}>{k.id === 'event_plan' ? $t(K + 'tile_planners_sub', 'Decoration, stage, photo, music and more') : $t(K + 'tile_catering_sub', 'Weddings, birthdays, office and house functions, bulk food')}</Text></Card>)}</View>
    {st.events.length ? <><Text style={[T.h3, { marginTop: S.lg }]} accessibilityRole="header">{$t(K + 'events', 'What is the occasion?')}</Text>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm, paddingVertical: S.sm }}>{st.events.map(ev => <Chip key={ev.id} label={ev.name} onPress={() => open('catering', { event: ev.id })} />)}</ScrollView></> : null}
    {st.cuisines.length ? <><Text style={[T.h3, { marginTop: S.md }]} accessibilityRole="header">{$t(K + 'cuisines', 'Cuisines')}</Text>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm, paddingVertical: S.sm }}>{st.cuisines.map(c => <Chip key={c} label={c} onPress={() => open('catering', { cuisine: c })} />)}</ScrollView></> : null}
    <Card style={{ marginTop: S.lg }}>
      <Row icon="calendar" title={$t(K + 'my_bookings', 'My bookings')} sub={live.length ? $t(K + 'n_live', '{n} under way').replace('{n}', String(live.length)) : $t(K + 'none_live', 'Nothing under way')} onPress={() => navigation.navigate('MyBookings')} />
      {live.slice(0, 3).map(b => <Row key={b.id} icon="gift" title={b.store.name} sub={[b.event, b.day, stateWord(b.state, $t)].join(' · ')} onPress={() => navigation.navigate('CateringBooking', { id: b.id })} />)}
      {parts.quotes && live.filter(b => b.quotes?.length).length > 1 ? <Row icon="chart" title={$t(K + 'compare', 'Compare quotes')} sub={$t(K + 'compare_sub', 'Quotes from different providers, side by side')} onPress={() => navigation.navigate('CateringCompare', { ids: live.filter(b => b.quotes?.length).map(b => b.id) })} /> : null}
      <Row icon="bookmark" title={$t(K + 'saved', 'Saved providers')} sub={st.saved.length ? $t(K + 'n_saved', '{n} saved').replace('{n}', String(st.saved.length)) : $t(K + 'none_saved', 'None yet')} onPress={() => open('catering', { saved: true })} />
      <Row icon="shop" title={$t(K + 'food_orders', 'Order food today')} sub={$t(K + 'food_orders_sub', 'Meals and bulk food from shops near you')} onPress={() => navigation.navigate('ShopHome', { kind: 'food' })} />
    </Card>
    {st.mine.length ? <Card style={{ marginTop: S.md }}>{st.mine.map(sid => <Row key={sid} icon="users" title={$t(K + 'my_desk', 'My provider desk')} sub={$t(K + 'my_desk_sub', 'Enquiries, quotes and bookings')} onPress={() => navigation.navigate('CateringDesk', { id: sid })} />)}</Card>
      : <Card style={{ marginTop: S.md }}><Row icon="plus" title={$t(K + 'join', 'Offer catering or event planning')} sub={$t(K + 'join_sub', 'Open your store, then switch catering on in it')} onPress={() => navigation.navigate('ShopStoreOpen')} /></Card>}
    {raji ? <Btn small kind="ghost" icon="spark" title={$t(K + 'ask_raji', 'Ask RAJI about catering')} style={{ marginTop: S.md, alignSelf: 'flex-start' }} onPress={() => navigation.navigate('RajiAsk', { text: $t(K + 'raji_q', 'Help me plan food for my event') })} /> : null}
  </Screen>;
}
