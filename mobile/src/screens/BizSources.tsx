// Where customers come from (server: backend/app/growth_view.py, switch growthView; doors from lead_doors.py, switch leadDoors; both OFF).
// Counts of the business's own chats, orders and forms only: nothing is estimated, and a part that is off shows nothing instead of a guess.
// Not BizGrowth.tsx: that screen is biz_growth.py's friend offers, customers and order messages, which this one doesn't repeat.
import React, { useCallback, useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { CBtn, CCard, CHeader, CScreen, CSegmented, ct } from '../chat/ui';
import { CC } from '../chat/theme';
import { S } from '../theme/tokens';
import { call } from '../lib/api';
import { t as $t } from '../lib/config';
import { plural } from '../lib/plural';
import { rupeesOf } from '../lib/bizShopRules';

type Row = { door: string; chats: number; orders: number; sales: number; per100: number | null };
type Growth = { days: number; doors: Row[]; total: { chats: number; orders: number; sales: number }; best: string | null; quiet: string | null; doorsOn: boolean;
  answered: { chats: number; answered: number; received: number; sent: number } | null; forms: Record<string, number> | null; note: string };
const K = 'app.screens.BizSources.';
const DOOR: Record<string, string> = { post: 'Your posts', word: 'Comment a word', list: 'Business list', store: 'Your Shop page', friend: 'Friends', form: 'Lead forms', ad: 'Ads',
  group: 'Local groups', outreach: 'Messages you sent', search: 'Search', other: 'Something else', direct: 'Not known' };
const door = (d: string) => $t(K + 'door_' + d, DOOR[d] ?? d);

function Bar({ value, max, color, light }: { value: number; max: number; color: string; light?: boolean }) {
  return <View style={{ flex: 1, height: 10, borderRadius: 5, backgroundColor: CC.line, overflow: 'hidden' }}><View style={{ width: `${Math.round((value / max) * 100)}%`, height: '100%', borderRadius: 5, backgroundColor: color, opacity: light ? 0.45 : 1 }} /></View>;
}
function Stat({ label, value }: { label: string; value: string }) {
  return <View style={{ flex: 1, minWidth: 96, padding: S.md, borderRadius: 14, backgroundColor: CC.aquaSoft }}><Text style={{ fontSize: 22, fontWeight: '800', color: CC.ink }}>{value}</Text><Text style={ct.small}>{label}</Text></View>;
}

export function BizSources() {
  const [days, setDays] = useState<'7' | '30' | '90'>('30'); const [g, setG] = useState<Growth | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { setErr(null); call<Growth>('GET', `/me/biz-growth?days=${days}`).then(setG).catch(e => setErr(e?.message ?? $t(K + 'failed', 'That didn’t work. Try again.'))); }, [days]);
  useEffect(load, [load]);
  const max = Math.max(1, ...(g?.doors ?? []).map(r => Math.max(r.chats, r.orders)));
  return <View style={{ flex: 1 }}><CScreen onRefresh={load}>
    <CHeader title={$t(K + 'title', 'Where customers come from')} sub={$t(K + 'sub', 'Your own chats and orders, counted. Nothing is estimated.')} />
    <CSegmented options={[{ key: '7', label: $t(K + 'd7', '7 days') }, { key: '30', label: $t(K + 'd30', '30 days') }, { key: '90', label: $t(K + 'd90', '90 days') }]} value={days} onChange={setDays} style={{ marginBottom: S.md }} />
    {!g ? <><Text style={ct.small}>{err ?? $t('app.chat.BizChatTools.loading', 'Loading…')}</Text>{err ? <CBtn small kind="ghost" title={$t('app.chat.BizInbox.retry', 'Try again')} onPress={load} /> : null}</> : <>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.md }}>
        <Stat label={$t(K + 'chats', 'Chats begun')} value={String(g.total.chats)} /><Stat label={$t(K + 'orders', 'Orders')} value={String(g.total.orders)} /><Stat label={$t(K + 'sales', 'Sales')} value={rupeesOf(g.total.sales) ?? '₹0'} /></View>
      {g.best || g.quiet ? <CCard style={{ marginBottom: S.md, gap: 4 }}>
        {g.best ? <Text style={{ color: CC.ink }}>{$t(K + 'best', 'Most orders came from {d}.').replace('{d}', door(g.best))}</Text> : null}
        {g.quiet ? <Text style={ct.small}>{$t(K + 'quiet', '{d} brings chats but no order yet. A reply with your products may help.').replace('{d}', door(g.quiet))}</Text> : null}</CCard> : null}
      <CCard style={{ marginBottom: S.md, gap: S.md }}>
        <Text style={ct.h3}>{$t(K + 'by_door', 'By how they found you')}</Text>
        {!g.doorsOn ? <Text style={ct.small}>{$t(K + 'doors_off', 'Turn on "Came from" to see each door. Until then every order counts as your Shop page.')}</Text> : null}
        {g.doors.length ? g.doors.map(r => <View key={r.door} style={{ gap: 6 }} accessible accessibilityLabel={`${door(r.door)}: ${plural(r.chats, $t(K + 'c_one', '{n} chat'), $t(K + 'c', '{n} chats')).replace('{n}', String(r.chats))}, ${plural(r.orders, $t(K + 'o_one', '{n} order'), $t(K + 'o', '{n} orders')).replace('{n}', String(r.orders))}`}>
          <View style={{ flexDirection: 'row', justifyContent: 'space-between' }}><Text style={{ fontWeight: '700', color: CC.ink }}>{door(r.door)}</Text>
            <Text style={ct.small}>{!r.chats ? rupeesOf(r.sales) ?? '' : r.orders <= r.chats ? $t(K + 'ended', '{o} of {c} ended in an order').replace('{o}', String(r.orders)).replace('{c}', String(r.chats)) : $t(K + 'more', '{o} orders from {c} chats').replace('{o}', String(r.orders)).replace('{c}', String(r.chats))}</Text></View>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}><Text style={[ct.small, { width: 76 }]}>{plural(r.chats, $t(K + 'c_one', '{n} chat'), $t(K + 'c', '{n} chats')).replace('{n}', String(r.chats))}</Text><Bar value={r.chats} max={max} color={CC.aqua} light /></View>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}><Text style={[ct.small, { width: 76 }]}>{plural(r.orders, $t(K + 'o_one', '{n} order'), $t(K + 'o', '{n} orders')).replace('{n}', String(r.orders))}</Text><Bar value={r.orders} max={max} color={CC.aqua} /></View>
        </View>) : <Text style={ct.small}>{$t(K + 'empty', 'Nothing in these days yet.')}</Text>}
      </CCard>
      {g.answered ? <CCard style={{ marginBottom: S.md }}><Text style={ct.h3}>{$t(K + 'answered', 'Chats you answered')}</Text>
        <Text style={{ color: CC.ink }}>{$t(K + 'answered_n', '{a} of {c} chats got an answer').replace('{a}', String(g.answered.answered)).replace('{c}', String(g.answered.chats))}</Text></CCard> : null}
      {g.forms && Object.keys(g.forms).length ? <CCard style={{ marginBottom: S.md, gap: 4 }}><Text style={ct.h3}>{$t(K + 'forms', 'Lead form answers by place')}</Text>
        {Object.entries(g.forms).map(([k, n]) => <View key={k} style={{ flexDirection: 'row', justifyContent: 'space-between' }}><Text style={{ color: CC.ink }}>{k}</Text><Text style={{ color: CC.ink, fontWeight: '700' }}>{n}</Text></View>)}</CCard> : null}
      <Text style={ct.small}>{$t(K + 'note', 'Counts of your own chats, orders and forms. Never a person’s name or words.')}</Text>
    </>}
  </CScreen></View>;
}
