/** The price of a ride in its parts, and what waiting costs (vibeloop15; rideFares and rideWaiting on the server, both OFF). Nothing is worked out here: the server's numbers are shown. */
import React from 'react';
import { Text, View } from 'react-native';
import { Card } from '../components/UI';
import { t as $t } from '../lib/config';
import { rupees } from '../lib/locale';
import { S, T } from '../theme/tokens';

export type Waits = { free: number; per: number; most: number };
export type FarePart = { key: string; name: string; amount: number; minutes?: number };
const NAME = (k: string, d: string): string => ({ start: $t('app.lift.part.start', 'Start'), way: $t('app.lift.part.way', 'The way'), time: $t('app.lift.part.time', 'Time'), least: $t('app.lift.part.least', 'Up to the least fare'), night: $t('app.lift.part.night', 'Night'), day: $t('app.lift.part.day', 'Special day'), wait: $t('app.lift.part.wait', 'Waiting') } as Record<string, string>)[k] ?? d;
export const waitsLine = (w: Waits): string => $t('app.lift.waits', 'Waiting: {f} minutes free, then {p} a minute, at most {m} minutes. It is added when the ride starts.').replace('{f}', String(w.free)).replace('{p}', rupees(w.per)).replace('{m}', String(w.most));
export const addsLine = (a: string[]): string => a.map(k => (k === 'night' ? $t('app.lift.adds_night', 'The night price is in it.') : $t('app.lift.adds_day', 'The price of a special day is in it.'))).join(' ');

export function FareParts({ parts, waits, before }: { parts?: FarePart[]; waits?: Waits; before: boolean }) {
  if (!parts?.length && !(waits && before)) return null;
  return <Card style={{ marginTop: S.md }}>{parts?.length ? <><Text style={T.h3}>{$t('app.lift.parts', 'The fare in parts')}</Text>{parts.map(p => <View key={p.key} accessible style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.md, marginTop: 6 }}><Text style={[T.body, { flex: 1 }]}>{NAME(p.key, p.name)}{p.minutes ? `, ${$t('app.lift.part.min', '{n} minutes').replace('{n}', String(p.minutes))}` : ''}</Text><Text style={T.body}>{rupees(p.amount)}</Text></View>)}</> : null}
    {waits && before ? <Text style={[T.small, { marginTop: 6 }]}>{waitsLine(waits)}</Text> : null}</Card>;
}
