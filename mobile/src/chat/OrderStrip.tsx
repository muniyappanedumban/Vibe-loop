// Under the chat of a shop order (server shop_chat.py; shopOrderChat, OFF): the order itself and its bill. Nothing is copied into the chat.
import React from 'react';
import { View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { Chip } from '../components/UI';
import { t as $t } from '../lib/config';
import { PaperFiles, billOf } from '../shop/PaperFiles';
import { S } from '../theme/tokens';
import type { Conv } from './useChat';

export function OrderStrip({ c, show }: { c: Conv; show: (m: string, k?: 'err') => void }) {
  const nav = useNavigation<any>(), x = c.shopOrder; if (!x) return null;
  return <View style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: S.xs, paddingHorizontal: S.md, paddingVertical: S.xs }}><Chip icon="shop" label={$t('app.chat.OrderStrip.order', 'Order')} onPress={() => (x.store ? nav.navigate('ShopStoreOrder', { id: x.store, part: x.part }) : nav.navigate('ShopOrder', { id: x.order }))} />
    <PaperFiles path={billOf(x)} name={c.title.split(':')[0]} show={show} /></View>;
}
