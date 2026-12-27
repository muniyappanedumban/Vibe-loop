import React from 'react';
import { Image, Text } from 'react-native';
import { Card, Row } from '../components/UI';
import { t as $t } from '../lib/config';
import { mediaUri } from '../lib/mediaUri';
import { S, T } from '../theme/tokens';

/** What the passenger wrote for the driver, on the driver's own order page. */
export function LiftTold({ order, name }: { order: { id: string; notes?: { bag?: string; pet?: boolean; spot?: string } }; name: string }) {
  const n = order.notes; if (!n || !(n.bag || n.pet || n.spot)) return null;
  const size: Record<string, string> = { S: $t('app.lift.bag_s', 'A small bag'), M: $t('app.lift.bag_m', 'A medium bag'), L: $t('app.lift.bag_l', 'A big bag') };
  return <Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t('app.lift.from_them', '{a} tells you').replace('{a}', name || $t('app.lift.them', 'Your passenger'))}</Text>
    {n.bag ? <Row icon="shop" title={size[n.bag] ?? n.bag} /> : null}{n.pet ? <Row icon="heart" title={$t('app.lift.pet_told', 'A pet comes along')} /> : null}
    {n.spot ? <><Text style={T.small}>{$t('app.lift.spot_told', 'The pick-up spot looks like this')}</Text><Image source={{ uri: mediaUri(n.spot) ?? n.spot }} accessibilityLabel={$t('app.lift.spot', 'Photo of the pick-up spot')} style={{ width: '100%', height: 180, borderRadius: 14, marginTop: S.sm }} /></> : null}</Card>;
}
