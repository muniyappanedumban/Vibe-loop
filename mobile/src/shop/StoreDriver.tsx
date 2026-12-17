// Who comes for the packet, on the store's page of one order (server shop_drivers.seen_by_store; shopLiveMap, OFF). Gone when it is handed over.
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { Map } from '../chat/LiveLocation';
import { Btn, Card } from '../components/UI';
import { t as $t } from '../lib/config';
import { S, T } from '../theme/tokens';
import { far } from './driver';
import type { Coming } from './storeTypes';

const K = 'app.shop.store.';
export function StoreDriver({ d }: { d: Coming }) {
  const [tall, setTall] = useState(false);
  return <Card style={{ marginBottom: S.md }}><Text style={T.h3} accessibilityLiveRegion="polite">{d.minutes != null ? $t(K + 'comes_in', '{a} is here in about {n} minutes').replace('{a}', d.name).replace('{n}', String(d.minutes)) : d.back ? $t(K + 'comes_back', '{a} brings the order back').replace('{a}', d.name) : $t(K + 'comes', '{a} comes for this order').replace('{a}', d.name)}</Text>
    <Text style={T.small}>{[d.back && d.minutes != null ? $t(K + 'back_word', 'Brings it back') : '', d.metres != null ? $t('app.shop.Track.away', '{d} away').replace('{d}', far(d.metres)!) : ''].filter(Boolean).join(', ')}</Text>
    {d.live && d.map ? <View style={{ marginTop: S.sm }}><Map at={d.live} you={d.store} youName={$t('app.shop.Track.store', 'Store')} bg={d.map} letter={d.name.charAt(0).toUpperCase()} tall={tall} /><Btn small kind="ghost" style={{ alignSelf: 'flex-start', marginTop: 6 }} title={tall ? $t('app.shop.Track.smaller', 'Smaller map') : $t('app.shop.Track.bigger', 'Bigger map')} onPress={() => setTall(!tall)} /></View> : null}</Card>;
}
