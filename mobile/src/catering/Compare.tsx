// Compare quotes: the open quotes of two or more live bookings side by side (total, a guest, menu, services, delivery, free that day, cancellation, stars), as the server lines them up.
import React from 'react';
import { ScrollView, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Header, LoadState, Screen, Tag } from '../components/UI';
import { Card } from '../components/CompactCard';
import { t as $t } from '../lib/config';
import { inr } from '../lib/locale';
import { bold, useLoad } from '../screens/shop/bits';
import { api, K, Stars, useCateringOn, useParts } from './kit';
import { stateWord, type Compare } from './rules';

const cell = { width: 128, paddingVertical: 6, paddingRight: S.sm } as const;

export function CateringCompare({ navigation, route }: any) {
  const on = useCateringOn(); const parts = useParts(); const ids: string[] = (route?.params?.ids ?? []).map(String);
  const q = useLoad<{ rows: Compare[] }>(() => api.compare(ids), [ids.join(','), on]); const rows = q.d?.rows ?? null;
  const title = $t(K + 'compare', 'Compare quotes');
  if (!on || !parts.quotes) return <Screen><Header title={title} /><LoadState empty={$t(K + 'quotes_off', 'Quotes aren’t open here yet.')} /></Screen>;
  if (ids.length < 2) return <Screen><Header title={title} /><LoadState empty={$t(K + 'compare_two', 'Ask two or more providers for a quote, then compare them here.')} /></Screen>;
  if (!rows) return <Screen><Header title={title} />{q.state}</Screen>;
  if (!rows.length) return <Screen><Header title={title} /><LoadState empty={$t(K + 'compare_none', 'No quotes have come in yet.')} /></Screen>;
  const priced = rows.filter(r => r.total != null); const best = priced.length ? priced.reduce((a, b) => ((b.total ?? 0) < (a.total ?? 0) ? b : a), priced[0]) : null;
  const lines: { label: string; of: (r: Compare) => React.ReactNode }[] = [
    { label: $t(K + 'cmp_total', 'You pay the provider'), of: r => <Text style={[T.body, bold()]}>{r.total != null ? inr(r.total) : '—'}</Text> },
    { label: $t(K + 'cmp_guest', 'A guest'), of: r => <Text style={T.body}>{r.perGuest != null ? inr(r.perGuest) : '—'}</Text> },
    { label: $t(K + 'cmp_menu', 'Menu or package'), of: r => <Text style={T.small}>{r.menu || '—'}</Text> },
    { label: $t(K + 'cmp_services', 'Services'), of: r => <Text style={T.small}>{r.services?.length ? r.services.join(', ') : '—'}</Text> },
    { label: $t(K + 'cmp_delivery', 'Delivery or set-up'), of: r => <Text style={T.small}>{r.delivery ? inr(r.delivery) : $t(K + 'included', 'Included')}</Text> },
    { label: $t(K + 'cmp_free', 'Free that day'), of: r => <Text style={T.small}>{r.free ? $t(K + 'yes', 'Yes') : $t(K + 'busy_day', 'Busy that day')}</Text> },
    { label: $t(K + 'cmp_cancel', 'Cancellation'), of: r => <Text style={T.small}>{r.cancel || '—'}</Text> },
    { label: $t(K + 'cmp_stars', 'Rating'), of: r => (r.stars != null ? <Stars n={r.stars} /> : <Text style={T.small}>{$t(K + 'no_reviews_short', 'No reviews yet')}</Text>) },
  ];
  return <Screen><Header title={title} />
    <ScrollView contentContainerStyle={{ padding: S.lg, paddingBottom: 48 }}>
      <Text style={T.small}>{$t(K + 'compare_note', 'Every figure comes from the provider’s quote. Open a booking to accept a quote or ask for a change.')}</Text>
      <Card style={{ marginTop: S.md }}><ScrollView horizontal showsHorizontalScrollIndicator={false}><View>
        <View style={{ flexDirection: 'row' }}><View style={cell} />{rows.map(r => <View key={r.bid} style={cell}><Text style={[T.body, bold()]} numberOfLines={2}>{r.provider.name}</Text><Text style={T.tiny}>{stateWord(r.state, $t)}{r.quoteV ? ` · ${$t(K + 'quote_v', 'Quote {v}').replace('{v}', String(r.quoteV))}` : ''}</Text>{best && r.bid === best.bid ? <Tag label={$t(K + 'lowest', 'Lowest')} color={C.ink} bg={C.violetSoft} /> : null}</View>)}</View>
        {lines.map(l => <View key={l.label} style={{ flexDirection: 'row', borderTopWidth: 1, borderTopColor: C.line }}><View style={cell}><Text style={T.small}>{l.label}</Text></View>{rows.map(r => <View key={r.bid} style={cell}>{l.of(r)}</View>)}</View>)}
        <View style={{ flexDirection: 'row', borderTopWidth: 1, borderTopColor: C.line }}><View style={cell} />{rows.map(r => <View key={r.bid} style={cell}><Btn small kind="ghost" title={$t(K + 'open', 'Open')} onPress={() => navigation.navigate('CateringBooking', { id: r.bid })} /></View>)}</View>
      </View></ScrollView></Card>
    </ScrollView></Screen>;
}
