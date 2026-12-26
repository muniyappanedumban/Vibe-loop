// Opening hours of a store: the same times for the days that are ticked; one day can have its own.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { Btn, Chip, Field } from '../components/UI';
import { t as $t } from '../lib/config';
import { S, T } from '../theme/tokens';
import { wrap } from './storeKit';
import { DAYWORD, dayName } from './StoreOpen';
import { goodTime, hourLines } from './storeRules';
import { DAYS, type Day, type Hours } from './storeTypes';

const K = 'app.shop.store.';

export function HoursEdit({ value, onChange }: { value: Hours; onChange: (h: Hours) => void }) {
  const first = DAYS.find(d => value[d]?.length), [days, setDays] = useState<Day[]>(first ? DAYS.filter(d => JSON.stringify(value[d]) === JSON.stringify(value[first])) : ['mon', 'tue', 'wed', 'thu', 'fri', 'sat']);
  const [from, setFrom] = useState(first ? value[first]![0][0] : '09:00'), [to, setTo] = useState(first ? value[first]![0][1] : '20:00'); const lines = hourLines(value), a = goodTime(from), b = goodTime(to), ok = !!a && !!b && a !== b && days.length > 0;
  const set = () => { if (ok) onChange({ ...value, ...Object.fromEntries(days.map(d => [d, [[a, b]]])) } as Hours); };
  useEffect(() => { if (!first) set(); }, []);      // the usual times stand there from the start; the person sees and changes them
  return <View><View style={wrap}>{DAYS.map((d, i) => <Chip key={d} label={dayName(i).slice(0, 3)} active={days.includes(d)} onPress={() => setDays(x => (x.includes(d) ? x.filter(y => y !== d) : DAYS.filter(y => y === d || x.includes(y))))} />)}</View>
    <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: S.md }}><View style={{ flex: 1 }}><Field label={$t(K + 'h_from', 'From')} value={from} onChangeText={setFrom} maxLength={5} placeholder="09:00" /></View><View style={{ flex: 1 }}><Field label={$t(K + 'h_to', 'To')} value={to} onChangeText={setTo} maxLength={5} placeholder="20:00" /></View></View>
    <View style={[wrap, { marginTop: S.sm }]}><Btn small kind="ghost" title={$t(K + 'h_set', 'Set these times')} disabled={!ok} onPress={set} />{days.some(d => value[d]?.length) ? <Btn small kind="ghost" title={$t(K + 'h_shut', 'Closed on these days')} onPress={() => onChange(Object.fromEntries(Object.entries(value).filter(([d]) => !days.includes(d as Day))))} /> : null}</View>
    <View style={{ marginTop: S.md }}>{lines.map(l => <Text key={l.days[0]} style={T.body}>{DAYWORD(l.days)}: {l.times}</Text>)}{lines.length && DAYS.some(d => !value[d]?.length) ? <Text style={T.small}>{$t(K + 'h_closed', 'Closed: {days}').replace('{days}', DAYS.map((d, i) => (value[d]?.length ? '' : dayName(i))).filter(Boolean).join(', '))}</Text> : null}</View></View>;
}
