// Points for bringing a friend (server: backend/app/shop_rewards.py; friendRewards, OFF). Shown on My points and on the invite page. Points are not money, and nobody is named.
import React from 'react';
import { Text } from 'react-native';
import { Btn, Card } from '../components/UI';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { inr, num } from '../lib/locale';
import { S, T } from '../theme/tokens';
import { useLoad } from '../screens/shop/bits';

const K = 'app.shop.friends.';
type Rule = { you: number; friend: number; days: number; least: number; month: number; got: number };
export function FriendPoints({ navigation }: { navigation?: any }) {
  const on = useSwitch('friendRewards'); const { d } = useLoad(() => (on ? call<Rule>('GET', '/shop/points/friends').catch(() => null) : Promise.resolve(null)), [on]);
  if (!on || !d) return null;
  const n = (x: number) => $t('app.shop.points_n', '{n} points').replace('{n}', num(x));
  return <Card style={{ marginTop: S.md }}><Text style={T.h3} accessibilityRole="header">{$t(K + 'title', 'Bring a friend to the shop')}</Text>
    <Text style={[T.body, { marginTop: S.xs }]}>{$t(K + 'what', 'When a friend you invited finishes a first order or booking, you get {a} and your friend gets {b}.').replace('{a}', n(d.you)).replace('{b}', n(d.friend))}</Text>
    <Text style={[T.small, { marginTop: S.xs }]}>{[$t(K + 'days', 'It counts in the first {n} days after joining.').replace('{n}', num(d.days)), d.least ? $t(K + 'least', 'An order counts from {p}.').replace('{p}', inr(d.least)) : '', $t(K + 'month', 'At most {n} friends in a month.').replace('{n}', num(d.month)), $t(K + 'phone', 'Two accounts on one phone don’t count.'), $t(K + 'not_money', 'Points are not money. You never see who it was.')].filter(Boolean).join(' ')}</Text>
    {d.got > 0 ? <Text style={[T.body, { marginTop: S.xs }]}>{$t(K + 'got', 'So far: {n}').replace('{n}', n(d.got))}</Text> : null}
    {navigation ? <Btn small style={{ marginTop: S.md, alignSelf: 'flex-start' }} title={$t('app.screens.InviteLink.title', 'Invite friends')} onPress={() => navigation.navigate('InviteLink')} /> : null}</Card>;
}
