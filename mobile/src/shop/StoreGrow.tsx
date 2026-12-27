// A part of "Grow my store": where buyers come from (growthView, OFF). Server: shop_doors.py. The 12 weeks of posts are their own page (screens/BizContentPlan.tsx).
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { Card, Chip, LoadState, Row, Section } from '../components/UI';
import { call, online } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { C, S, T } from '../theme/tokens';
import { doorWord } from './StoreFrom';
import { bar, type Door, type Growth } from './growRules';
import { useLoad, wrap } from './storeKit';

const K = 'app.shop.grow.'; const enc = encodeURIComponent;

function Bars({ rows }: { rows: { door: Door; people: number }[] }) {
  return <View>{rows.map(r => { const name = r.door === 'other' ? $t(K + 'rest', 'All others together') : doorWord(r.door), n = $t(K + 'about', 'about {n}').replace('{n}', String(r.people));
    return <View key={r.door} accessible accessibilityLabel={`${name}, ${n}`} style={{ marginTop: S.sm }}><View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.sm }}><Text style={[T.body, { flex: 1 }]}>{name}</Text><Text style={[T.body, { fontWeight: '700' }]}>{n}</Text></View>
      <View style={{ height: 8, borderRadius: 4, backgroundColor: C.line, marginTop: 4, overflow: 'hidden' }}><View style={{ height: 8, borderRadius: 4, width: `${bar(r.people, rows)}%`, backgroundColor: C.violet }} /></View></View>; })}</View>;
}
const signWord = (s: Growth['signs'][number]): string => s.key === 'top' ? $t(K + 'sg_top', 'Most buyers: {d}').replace('{d}', doorWord(s.door)) : ({ more: $t(K + 'sg_more', '{p}% more buyers than in the days before'), fewer: $t(K + 'sg_fewer', '{p}% fewer buyers than in the days before'), same: $t(K + 'sg_same', 'About as many buyers as in the days before'), back: $t(K + 'sg_back', '{p}% had bought from you before') }[s.key]).replace('{p}', String(s.percent));

export function GrowthView({ id }: { id: string }) {
  const on = useSwitch('growthView'); const [days, setDays] = useState(30); const l = useLoad<Growth>(on && id ? () => call('GET', `/shop/stores/${enc(id)}/growth?days=${days}`) : null, [on, id, days]); const v = l.v;
  if (!on) return null;
  const few = v ? $t(K + 'few', 'Not enough yet. A number is shown from {n} buyers.').replace('{n}', String(v.least)) : '';
  return <Section title={$t(K + 'from', 'Where your buyers come from')}><View style={[wrap, { marginBottom: S.sm }]}>{[7, 30, 90].map(d => <Chip key={d} label={$t(K + 'days', '{n} days').replace('{n}', String(d))} active={days === d} onPress={() => setDays(d)} />)}</View>
    <LoadState loading={!v && !l.err} err={l.err} onRetry={l.load} offline={!online()} />
    {v ? <Card>{v.buyers != null ? <Text style={T.h3}>{$t(K + 'buyers', 'About {n} buyers').replace('{n}', String(v.buyers))}</Text> : null}
      {v.doors.length ? <Bars rows={v.doors} /> : <Text style={T.body}>{few}</Text>}
      {v.itself != null ? <Text style={[T.body, { marginTop: S.md }]}>{$t(K + 'itself', 'About {p}% came by themselves: found you in the shop, heard of you, walked past or bought before.').replace('{p}', String(v.itself))}</Text> : null}
      {v.signs.map(s => <Row key={s.key} icon={s.key === 'fewer' ? 'flag' : 'chart'} title={signWord(s)} />)}
      <Text style={[T.small, { marginTop: S.sm }]}>{v.asks ? $t(K + 'note', 'Counted from orders where the door is known. Small groups are hidden, so nobody can be picked out.') : $t(K + 'note_off', 'New orders don’t get a door now, so nothing new is counted here.')}</Text></Card> : null}
    {v?.leads.length ? <Card style={{ marginTop: S.sm }}><Text style={T.h3}>{$t(K + 'leads', 'Answers to your forms')}</Text><Bars rows={v.leads} /></Card> : null}</Section>;
}
