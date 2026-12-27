// What people say about the driver (server driver_stars.py; driverStars, OFF): the driver's own page, its row, and the ready sentences after a lift.
import React from 'react';
import { Text, View } from 'react-native';
import { Card, Chip, Header, LoadState, Row, Screen, Segmented } from '../components/UI';
import { SkyStars } from '../components/SkyGlyph';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { S, T } from '../theme/tokens';
import { useLoad } from '../screens/shop/bits';
import { Bar } from '../screens/shop/Product';
import { flip, inOrder, toNext, type DriverSaid, type Said, type StarSum } from './driverStarsRules';

const K = 'app.shop.DriverStars.', gap = { marginBottom: S.md } as const, wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: S.sm } as const;
const title = () => $t(K + 'title', 'What people say');
const word = (x: Said): string => $t(K + 'said_' + x.key, x.name);

export function StarsRow({ navigation }: { navigation: any }) {
  return useSwitch('driverStars') ? <Row icon="star" title={title()} sub={$t(K + 'sub', 'Your stars from all people together')} onPress={() => navigation.navigate('DriverStars')} /> : null;
}

/** The ready sentences a person can pick for the driver. */
export function SaidPick({ all, stars, value, onChange }: { all: Said[]; stars: number; value: string[]; onChange: (v: string[]) => void }) {
  return <View style={gap}><Text style={T.small}>{$t(K + 'pick', 'Pick what fits, if you want. The driver sees only how many people said it, not who.')}</Text>
    <View style={[wrap, { marginTop: S.sm }]}>{inOrder(all, stars).map(x => <Chip key={x.key} label={word(x)} active={value.includes(x.key)} onPress={() => onChange(flip(value, x.key))} />)}</View></View>;
}

function Sum({ s, step }: { s: StarSum; step: number }) {
  return <>{s.stars == null ? null : <Card style={{ ...gap, gap: S.sm }}><View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md }}><Text style={T.h1}>{s.stars.toFixed(1)}</Text><View style={{ flex: 1 }}><SkyStars n={Math.round(s.stars)} size={22} /><Text style={T.small}>{$t(K + 'from', 'From {n} people').replace('{n}', String(s.count))}</Text></View></View>
    {(['5', '4', '3', '2', '1'] as const).map(k => <Bar key={k} n={k} d={s} />)}</Card>}
    <Text style={[T.small, gap]}>{s.stars == null ? $t(K + 'few', 'Your stars show here after {n} more.').replace('{n}', String(toNext(s, step))) : $t(K + 'next', 'New stars are added after {n} more.').replace('{n}', String(toNext(s, step)))} {$t(K + 'why', 'We add {n} at a time, so nobody can tell who gave them.').replace('{n}', String(step))}</Text></>;
}

export function DriverStars() {
  const on = useSwitch('driverStars'); const [of, setOf] = React.useState<'lift' | 'delivery'>('lift');
  const { d, err, load } = useLoad<DriverSaid | null>(() => on ? call<DriverSaid>('GET', '/me/driver/stars') : Promise.resolve(null), [on]);
  if (!on) return <Screen><Header title={title()} /><LoadState empty={$t('app.shop.part_off', 'This part is turned off.')} /></Screen>;
  if (!d) return <Screen><Header title={title()} /><LoadState loading={!err} err={err} onRetry={load} /></Screen>;
  return <Screen onRefresh={load}><Header title={title()} sub={$t(K + 'only_you', 'Only you see this page')} />
    <View style={gap}><Segmented options={[{ key: 'lift', label: $t(K + 'lifts', 'Rides and parcels') }, { key: 'delivery', label: $t(K + 'orders', 'Orders') }]} value={of} onChange={(v: string) => setOf(v as 'lift' | 'delivery')} /></View>
    <Sum s={d[of]} step={d.step} />
    {of === 'lift' && d.said.length ? <Card>{d.said.map(x => <Row key={x.key} icon={x.good ? 'heart' : 'info'} title={word(x)} right={<Text style={T.h3}>{x.n}</Text>} />)}</Card> : null}</Screen>;
}
