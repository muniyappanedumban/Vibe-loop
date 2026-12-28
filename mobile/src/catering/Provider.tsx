// One caterer or event planner: who they are, menus and packages (or the items a planner brings), team, pictures, past events, reviews, policy; Book, Chat, Save, Website.
import React, { useState } from 'react';
import { Image, ScrollView, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Avatar, Btn, Header, LoadState, Row, Screen, Segmented, Tag } from '../components/UI';
import { Card } from '../components/CompactCard';
import { t as $t } from '../lib/config';
import { inr } from '../lib/locale';
import { mediaUri } from '../lib/mediaUri';
import { bold, useLoad, wrap } from '../screens/shop/bits';
import { api, Head, K, LicenceBadges, Stars, useCateringOn, useRun, WebsiteButtons, when } from './kit';
import { ASPECTS, aspectWord, menuFrom, groupWord, kindWord, perWord, roleWord, showsItems, typeWord, vegWord, type Kind, type Menu, type Provider } from './rules';

export function MenuCard({ m, chosen, onPick }: { m: Menu; chosen?: boolean; onPick?: () => void }) {
  const from = menuFrom(m);
  return <Card style={{ marginTop: S.sm }} onPress={onPick}><View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.sm }}><Text style={bold()}>{m.name}</Text><Text style={bold()}>{from != null ? $t(K + 'from_per_guest', 'from {p} a guest').replace('{p}', inr(from)) : $t(K + 'quote_only', 'Price on quote')}</Text></View>
    <Text style={T.small}>{vegWord(m.kind, $t)}{m.perGuest?.veg != null && m.perGuest?.nonveg != null ? ` · ${$t(K + 'veg', 'Veg')} ${inr(m.perGuest.veg)} · ${$t(K + 'nonveg', 'Non-veg')} ${inr(m.perGuest.nonveg)}` : ''}{m.items.length ? ' · ' + m.items.join(', ') : ''}</Text>
    {m.about ? <Text style={T.small}>{m.about}</Text> : null}
    {m.includes?.length ? <Text style={T.small}>{$t(K + 'includes', 'Includes')}: {m.includes.join(', ')}</Text> : null}
    {m.slabs?.length ? <Text style={T.tiny}>{m.slabs.map(s => `${s.from}${s.to ? '–' + s.to : '+'}: ${[s.veg != null ? inr(s.veg) : '', s.nonveg != null ? inr(s.nonveg) : ''].filter(Boolean).join(' / ')}`).join(' · ')}</Text> : null}
    {chosen ? <Tag label={$t(K + 'chosen', 'Chosen')} /> : null}</Card>;
}

export function CateringProvider({ navigation, route }: any) {
  const on = useCateringOn(); const id = String(route?.params?.id ?? ''); const { toast, show, busy, run } = useRun();
  const q = useLoad<Provider>(() => api.provider(id), [id, on]); const d = q.d; const kind: Kind = (d?.kind ?? route?.params?.kind ?? 'catering') as Kind;
  const saved = useLoad(() => api.saved(), [on]); const isSaved = !!saved.d?.ids.includes(id);
  const [tab, setTab] = useState<'food' | 'team' | 'photos' | 'reviews' | 'policy'>('food');
  if (!on) return <Screen><Header title={$t(K + 'provider', 'Provider')} /><LoadState empty={$t(K + 'off', 'Catering and event bookings aren’t open here yet.')} /></Screen>;
  if (!d) return <Screen><Header title={$t(K + 'provider', 'Provider')} />{q.state}</Screen>;
  const items = d.items ?? []; const groups = [...new Set(items.map(i => i.group))];
  const toggleSave = () => run(async () => { const ids = saved.d?.ids ?? []; const r = await api.save(isSaved ? ids.filter(x => x !== id) : [...ids, id]); saved.put(r); show(isSaved ? $t(K + 'unsaved', 'Taken off your saved list') : $t(K + 'saved_ok', 'Saved')); });
  return <View style={{ flex: 1 }}><Screen onRefresh={q.load}><Header title={d.name} sub={[typeWord(d.type, $t), kindWord(kind, $t), d.km != null ? $t(K + 'km', '{n} km away').replace('{n}', String(d.km)) : ''].filter(Boolean).join(' · ')} />
    <Card><View style={{ flexDirection: 'row', gap: S.md, alignItems: 'center' }}><Avatar name={d.name} uri={d.logo ? mediaUri(d.logo) : null} size={64} /><View style={{ flex: 1 }}>
      <Text style={T.body}>{d.about}</Text>
      <View style={{ flexDirection: 'row', gap: 6, flexWrap: 'wrap', marginTop: 4 }}>{d.stars != null ? <Stars n={d.stars} after={` (${d.reviews.count})`} /> : null}<Text style={T.small}>{$t(K + 'done_n', '{n} events done').replace('{n}', String(d.done))}</Text>
        <Text style={T.small}>{$t(K + 'guests_range', '{a}–{b} guests').replace('{a}', String(d.guests.least)).replace('{b}', String(d.guests.most))}</Text>{d.minValue != null ? <Text style={T.small}>{$t(K + 'min_value', 'min {p}').replace('{p}', inr(d.minValue))}</Text> : null}</View></View></View>
      <View style={[wrap, { marginTop: S.sm }]}>{d.events.map(x => <Tag key={x} label={x} />)}{d.cuisines.map(x => <Tag key={x} label={x} color={C.ink} bg={C.violetSoft} />)}{d.diets.map(x => <Tag key={x} label={x} color={C.ink} bg={C.violetSoft} />)}</View>
      {d.areas.length ? <Text style={[T.small, { marginTop: 4 }]}>{$t(K + 'serves', 'Serves')}: {d.areas.join(', ')}{d.travelKm != null ? ` · ${$t(K + 'travels_km', 'travels up to {n} km').replace('{n}', String(d.travelKm))}` : ''}</Text> : null}
      {d.services.length ? <Text style={T.small}>{$t(K + 'services', 'Services')}: {d.services.join(', ')}</Text> : null}
      <WebsiteButtons p={d} />
      <LicenceBadges licences={d.licences} />
      <View style={{ flexDirection: 'row', gap: S.sm, flexWrap: 'wrap', marginTop: S.md }}>
        <Btn icon="calendar" title={$t(K + 'book', 'Book or ask for a quote')} onPress={() => navigation.navigate('CateringBook', { id, kind })} />
        {d.canChat ? <Btn small kind="ghost" icon="comment" title={$t(K + 'chat', 'Chat')} onPress={() => navigation.navigate('ShopStorePage', { id })} /> : null}
        <Btn small kind="ghost" icon="bookmark" title={isSaved ? $t(K + 'saved_btn', 'Saved') : $t(K + 'save', 'Save')} disabled={busy} onPress={toggleSave} /></View></Card>
    <Segmented value={tab} onChange={setTab} style={{ marginTop: S.md }} options={[{ key: 'food', label: showsItems(kind) ? $t(K + 'tab_items', 'What they bring') : $t(K + 'tab_food', 'Menus') }, { key: 'team', label: $t(K + 'tab_team', 'Team') }, { key: 'photos', label: $t(K + 'tab_photos', 'Photos') }, { key: 'reviews', label: $t(K + 'tab_reviews', 'Reviews') }, { key: 'policy', label: $t(K + 'tab_policy', 'Policy') }]} />
    {tab === 'food' ? <>
      {showsItems(kind) ? groups.length ? groups.map(g => <View key={g}><Head>{groupWord(g, $t)}</Head>{items.filter(i => i.group === g).map(i => <Row key={i.id} icon="gift" title={i.name} sub={`${inr(i.amount)} ${perWord(i.per, $t)}`} />)}</View>) : <LoadState empty={$t(K + 'no_items', 'The planner has not listed items yet. Ask for a quote.')} />
        : <>{d.packages.length ? <><Head>{$t(K + 'packages', 'Packages')}</Head>{d.packages.map(m => <MenuCard key={m.id} m={m} />)}</> : null}
          {d.menus.length ? <><Head>{$t(K + 'menus', 'Menus')}</Head>{d.menus.map(m => <MenuCard key={m.id} m={m} />)}</> : null}
          {!d.menus.length && !d.packages.length ? <LoadState empty={$t(K + 'no_menus', 'No menus listed yet. Ask for a custom menu and a quote.')} /> : null}
          {items.length ? <><Head>{$t(K + 'extras', 'Extras')}</Head>{items.map(i => <Row key={i.id} icon="gift" title={i.name} sub={`${groupWord(i.group, $t)} · ${inr(i.amount)} ${perWord(i.per, $t)}`} />)}</> : null}</>}</> : null}
    {tab === 'team' ? (d.team.length ? d.team.map((m, i) => <Card key={i} style={{ marginTop: S.sm }}><View style={{ flexDirection: 'row', gap: S.md, alignItems: 'center' }}><Avatar name={m.name} uri={m.photo ? mediaUri(m.photo) : null} size={48} /><View style={{ flex: 1 }}><Text style={bold()}>{m.name}</Text>
      <Text style={T.small}>{[roleWord(m.role, $t), m.experience, m.languages.join(', ')].filter(Boolean).join(' · ')}</Text>{m.skills.length ? <Text style={T.small}>{m.skills.join(', ')}</Text> : null}</View></View></Card>) : <LoadState empty={$t(K + 'no_team', 'No team listed yet.')} />) : null}
    {tab === 'photos' ? <>{d.gallery.length ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm, paddingVertical: S.sm }}>{d.gallery.map((g, i) => <View key={i}><Image source={{ uri: mediaUri(g.url) ?? g.url }} style={{ width: 160, height: 120, borderRadius: 12, backgroundColor: C.line }} accessibilityLabel={g.kind} /><Text style={T.tiny}>{g.caption || g.kind}</Text></View>)}</ScrollView> : null}
      {d.portfolio.length ? <><Head>{$t(K + 'past_events', 'Past events')}</Head>{d.portfolio.map((e, i) => <Row key={i} icon="star" title={e.event} sub={$t(K + 'past_line', '{n} guests · {d}').replace('{n}', String(e.guests)).replace('{d}', when(e.day))} />)}</> : null}
      {!d.gallery.length && !d.portfolio.length ? <LoadState empty={$t(K + 'no_photos', 'No photos yet.')} /> : null}</> : null}
    {tab === 'reviews' ? (d.reviews.count ? <Card style={{ marginTop: S.sm }}><Stars big n={d.reviews.stars ?? 0} after={` · ${$t(K + 'n_reviews', '{n} reviews').replace('{n}', String(d.reviews.count))}`} />
      {ASPECTS.filter(a => d.reviews.aspects?.[a] != null).map(a => <View key={a} style={{ flexDirection: 'row', justifyContent: 'space-between', paddingVertical: 2 }}><Text style={T.small}>{aspectWord(a, $t)}</Text><Stars n={d.reviews.aspects[a]} /></View>)}
      {(d.reviews.recent ?? []).map((r, i) => <View key={i} style={{ marginTop: S.sm, borderTopWidth: 1, borderTopColor: C.line, paddingTop: S.sm }}><View style={{ flexDirection: 'row', gap: S.sm, alignItems: 'center' }}>{r.stars?.overall != null ? <Stars n={r.stars.overall} /> : null}<Text style={T.tiny}>{when(r.at)}</Text></View>{r.text ? <Text style={T.body}>{r.text}</Text> : null}{r.reply ? <Text style={T.small}>{$t(K + 'reply_label', 'Provider')}: {r.reply}</Text> : null}</View>)}
      <Text style={T.tiny}>{$t(K + 'reviews_real', 'Only people whose event was completed can write a review.')}</Text></Card> : <LoadState empty={$t(K + 'no_reviews', 'No reviews yet.')} />) : null}
    {tab === 'policy' ? <Card style={{ marginTop: S.sm }}><Text style={bold()}>{$t(K + 'cancel_policy', 'Cancellation')}</Text><Text style={T.body}>{d.policy.cancel || '—'}</Text><Text style={[bold(), { marginTop: S.sm }]}>{$t(K + 'terms', 'Terms')}</Text><Text style={T.body}>{d.policy.terms || '—'}</Text></Card> : null}
    <LicenceBadges notice={d.notice} footer />
    <View style={wrap} />
  </Screen>{toast}</View>;
}
