// A small row of answers on the page they belong to: the ones that are open for this person, and a way to all of that part. Nothing is drawn while none is open.
import React from 'react';
import { Text, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { Chip } from '../components/UI';
import { useSwitch, t as $t } from '../lib/config';
import { S, T } from '../theme/tokens';
import { BOOK } from './lib/index';
import { loadHandy, swOf, useHandyStore } from './store';
import { K, nameOf } from './parts';

export function HandyRow({ sec, ids, navigation: given, style }: { sec: string; ids?: string[]; navigation?: any; style?: object }) {
  const own = useNavigation<any>(), navigation = given ?? own;
  const main = useSwitch('handy'), part = useSwitch(swOf(sec + '-')), items = useHandyStore(s => s.got?.items); React.useEffect(() => { if (main && part) void loadHandy(); }, [main, part]);
  if (!main || !part || !items) return null; const all = BOOK.filter(x => x.how === 'tool' && x.sec === sec && items[x.id]); const here = (ids ? all.filter(x => ids.includes(x.id.slice(sec.length + 1))) : all).slice(0, 4); if (!here.length) return null;
  return <View style={[{ gap: S.sm, marginTop: S.md }, style]}><Text accessibilityRole="header" style={T.h3}>{$t(K + 'title', 'Handy answers')}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
    {here.map(x => <Chip key={x.id} icon="bulb" label={nameOf(x)} onPress={() => navigation.navigate('HandyAnswer', { id: x.id })} />)}{all.length > here.length ? <Chip label={$t(K + 'all', 'All {n}').replace('{n}', String(all.length))} onPress={() => navigation.navigate('Handy', { sec })} /> : null}</View></View>;
}
