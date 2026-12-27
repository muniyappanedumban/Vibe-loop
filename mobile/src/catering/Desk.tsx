// Provider desk: today's numbers (enquiries, quotes, bookings by state, money owed by customers), the next events, the live and past bookings of the store, LoopVib's fees and plan, reviews.
// Each booking opens CateringBooking, where the provider says yes / no / sends a quote / preparing / ready / started / done / payment received.
import React, { useState } from 'react';
import { ScrollView, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Avatar, Btn, Header, LoadState, Row, Screen, Segmented, Tag } from '../components/UI';
import { Card } from '../components/CompactCard';
import { Icon } from '../components/Icon';
import { t as $t } from '../lib/config';
import { inr } from '../lib/locale';
import { mediaUri } from '../lib/mediaUri';
import { bold, useLoad, wrap } from '../screens/shop/bits';
import { api, Head, K, Line, useCateringOn, useParts, when } from './kit';
import { DONE_STATES, guestsOf, hhmm, kindWord, stateWord, type Desk, type View as BView } from './rules';

const Num = ({ n, label, icon }: { n: number | string; label: string; icon?: 'star' }) => <View style={{ flex: 1, minWidth: 96, paddingVertical: S.sm }}><View style={{ flexDirection: 'row', alignItems: 'center', gap: 4 }}>{icon ? <Icon name={icon} size={16} /> : null}<Text style={[T.h2, bold()]}>{n}</Text></View><Text style={T.small}>{label}</Text></View>;

export function BookingRow({ b, onPress }: { b: BView; onPress: () => void }) {
  const who = b.customer?.name ?? b.store?.name ?? '';
  return <Card style={{ marginTop: S.sm }} onPress={onPress}><View style={{ flexDirection: 'row', gap: S.md, alignItems: 'center' }}>
    <Avatar name={who} uri={b.store?.logo && !b.customer ? mediaUri(b.store.logo) : null} size={44} />
    <View style={{ flex: 1, minWidth: 0 }}><Text style={bold()} numberOfLines={1}>{who}</Text>
      <Text style={T.small}>{[b.eventName ?? b.event, b.day, `${hhmm(b.from)}–${hhmm(b.until)}`, $t(K + 'guests_n', '{n} guests').replace('{n}', String(guestsOf(b.guests))), b.kind ? kindWord(b.kind, $t) : ''].filter(Boolean).join(' · ')}</Text>
      {b.price ? <Text style={T.small}>{inr(b.price.total)}{b.pay?.said?.advance != null && b.pay?.confirmed?.advance == null ? ` · ${$t(K + 'said_paid', 'Customer says paid')}` : ''}</Text> : null}</View>
    <Tag label={stateWord(b.state, $t)} color={C.ink} bg={DONE_STATES.has(b.state) ? C.line : C.violetSoft} /></View></Card>;
}

export function CateringDesk({ navigation, route }: any) {
  const on = useCateringOn(); const parts = useParts(); const sid = String(route?.params?.id ?? '');
  const d = useLoad<Desk>(() => api.desk(sid), [sid, on]); const k = d.d;
  const [tab, setTab] = useState<'live' | 'past'>('live');
  const live = useLoad<{ rows: BView[] }>(() => api.bookings('store', sid), [sid, on]);
  const past = useLoad<{ rows: BView[] }>(() => (tab === 'past' ? api.bookings('store', sid, true) : Promise.resolve({ rows: [] })), [sid, on, tab]);
  const title = $t(K + 'desk', 'Provider desk');
  if (!on) return <Screen><Header title={title} /><LoadState empty={$t(K + 'off', 'Catering and event bookings aren’t open here yet.')} /></Screen>;
  if (!k) return <Screen><Header title={title} />{d.state}</Screen>;
  const rows = (tab === 'live' ? live.d?.rows : past.d?.rows) ?? null; const rowsState = tab === 'live' ? live.state : past.state;
  const open = (b: BView) => navigation.navigate('CateringBooking', { id: b.id });
  const waiting = Object.entries(k.byState).filter(([, n]) => n > 0); const nextRows = k.next.map(id => (live.d?.rows ?? []).find(b => b.id === id)).filter((b): b is BView => !!b);
  return <Screen><Header title={title} right={<Btn small kind="ghost" icon="more" title={$t(K + 'setup_short', 'Set-up')} onPress={() => navigation.navigate('CateringSetup', { id: sid })} />} />
    <ScrollView contentContainerStyle={{ padding: S.lg, paddingBottom: 48 }} keyboardShouldPersistTaps="handled">
      <Card><View style={[wrap, { justifyContent: 'space-between' }]}>
        <Num n={k.enquiries} label={$t(K + 'enquiries', 'New enquiries')} /><Num n={k.quotes} label={$t(K + 'quotes_open', 'Quotes to send')} /><Num n={inr(k.owed)} label={$t(K + 'owed', 'Customers still owe you')} />
        <Num n={k.reviews.stars != null ? k.reviews.stars.toFixed(1) : '—'} icon="star" label={$t(K + 'reviews_n', '{n} reviews').replace('{n}', String(k.reviews.count))} /></View>
        {waiting.length ? <View style={[wrap, { marginTop: S.sm }]}>{waiting.map(([s, n]) => <Tag key={s} label={`${stateWord(s, $t)} · ${n}`} color={C.ink} bg={C.violetSoft} />)}</View> : null}</Card>
      {nextRows.length ? <><Head>{$t(K + 'next_events', 'Next events')}</Head>{nextRows.map(b => <BookingRow key={b.id} b={b} onPress={() => open(b)} />)}</> : null}
      {(parts.fees || parts.plans) && (k.plan || k.fees.length) ? <><Head>{$t(K + 'loopvib_fees', 'LoopVib fees and plan')}</Head><Card>
        {k.plan ? <Line a={k.plan.name} b={$t(K + 'plan_until', 'until {d}').replace('{d}', when(k.plan.until))} /> : null}
        {k.fees.map((f, i) => <Line key={f.kind + i} a={f.name} b={f.paid ? $t(K + 'paid', 'Paid') : stateWord(f.state, $t)} />)}
        <Text style={[T.small, { marginTop: 4 }]}>{$t(K + 'fees_desk_note', 'Only these go to LoopVib. Food, staff, travel and equipment are paid to you directly by the customer.')}</Text></Card></> : null}
      <Head>{$t(K + 'bookings', 'Bookings')}</Head>
      <Segmented options={[{ key: 'live', label: $t(K + 'live', 'Live') }, { key: 'past', label: $t(K + 'past', 'Past') }]} value={tab} onChange={setTab} />
      {!rows ? rowsState : rows.length ? rows.map(b => <BookingRow key={b.id} b={b} onPress={() => open(b)} />) : <LoadState empty={tab === 'live' ? $t(K + 'none_live_store', 'No live bookings. New enquiries appear here and in your notifications.') : $t(K + 'none_past', 'No past bookings yet.')} />}
      <Row icon="bulb" title={$t(K + 'desk_help', 'How the desk works')} sub={$t(K + 'desk_help_sub', 'Say yes or no to an enquiry, send a quote, mark preparing, ready, started and done. Confirm each payment when the money reaches you.')} />
    </ScrollView></Screen>;
}
