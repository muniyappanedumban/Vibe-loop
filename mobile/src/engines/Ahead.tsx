// Stock forecast (features.stockForecast, OFF; owner yes 26 Dec 2026): what a small store runs out of, on which day and why, from its own sales. Server: backend/app/stock_ahead.py.
import React from 'react';
import { Pressable, Text, View } from 'react-native';
import { t as $t, useSwitch } from '../lib/config';
import { date } from '../lib/locale';
import { Card } from '../components/UI';
import { Icon } from '../components/Icon';
import { Head, Note, useRead } from '../ideas/kit';
import { C, S, T, vfs } from '../theme/tokens';

const K = 'app.engines.Ahead.';
type Why = { k: 'usual'; n: number } | { k: 'best'; day: number } | { k: 'festival'; name: string; times: number | null };
type Item = { productId: string; variantId: string | null; name: string; left: number; date: string; days: number; add: number; why: Why[] };
const days = () => [$t(K + 'mon', 'Monday'), $t(K + 'tue', 'Tuesday'), $t(K + 'wed', 'Wednesday'), $t(K + 'thu', 'Thursday'), $t(K + 'fri', 'Friday'), $t(K + 'sat', 'Saturday'), $t(K + 'sun', 'Sunday')];
export const whyWords = (w: Why): string => (w.k === 'usual' ? (w.n === 1 ? $t(K + 'usual_1', 'You sell about 1 a day.') : $t(K + 'usual', 'You sell about {n} a day.').replace('{n}', String(w.n))) : w.k === 'best' ? $t(K + 'best', '{d} is its best day.').replace('{d}', days()[w.day] ?? '')
  : w.times ? $t(K + 'festival_x', '{f} is near. Before festivals you sold {n} times as much.').replace('{f}', w.name).replace('{n}', String(w.times)) : $t(K + 'festival', '{f} is near.').replace('{f}', w.name));
const day = (i: Item) => (i.days <= 0 ? $t(K + 'today', 'Runs out today') : i.days === 1 ? $t(K + 'tomorrow', 'Runs out tomorrow') : $t(K + 'on', 'Runs out on {d}').replace('{d}', date(new Date(`${i.date}T12:00:00+05:30`), { weekday: 'long', day: 'numeric', month: 'short' })));

/** On the store's first page and on its stock page. Nothing is shown while nothing runs out soon. */
export function StockAhead({ id, onPick }: { id: string; onPick: (name: string) => void }) { return useSwitch('stockForecast') && id ? <Rows id={id} onPick={onPick} /> : null; }
function Rows({ id, onPick }: { id: string; onPick: (name: string) => void }) {
  const { d } = useRead<{ items: Item[]; warnDays: number }>(`/shop/stores/${encodeURIComponent(id)}/ahead`); if (!d?.items.length) return null;
  return <Card style={{ gap: S.sm, marginVertical: S.md }}><Head>{$t(K + 'title', 'Runs out soon')}</Head>
    {d.items.map(i => { const share = Math.max(0.04, Math.min(1, i.days / Math.max(1, d.warnDays))), near = i.days <= 2;
      return <Pressable key={i.productId + (i.variantId ?? '')} accessibilityRole="button" accessibilityLabel={`${i.name}. ${day(i)}. ${$t(K + 'left', '{n} left').replace('{n}', String(i.left))}. ${i.why.map(whyWords).join(' ')}`} onPress={() => onPick(i.name)} style={{ gap: 4, paddingVertical: S.xs, borderTopWidth: 1, borderTopColor: C.line }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}><Text style={[T.body, { flex: 1, fontWeight: '700' }]}>{i.name}</Text><Text style={{ flexShrink: 1, fontSize: vfs(14), fontWeight: '800', color: near ? C.danger : C.ink }}>{$t(K + 'left', '{n} left').replace('{n}', String(i.left))}</Text><Icon name="chevron" size={16} color={C.inkSoft} /></View>
        <View style={{ height: 6, borderRadius: 3, backgroundColor: C.track, overflow: 'hidden' }}><View style={{ width: `${Math.round(share * 100)}%`, height: 6, backgroundColor: near ? C.danger : C.violet }} /></View>
        <Text style={[T.small, { fontWeight: '700', color: near ? C.danger : C.ink }]}>{day(i)}</Text><Text style={T.small}>{i.why.map(whyWords).join(' ')} {$t(K + 'add', 'For two more weeks: about {n}.').replace('{n}', String(i.add))}</Text></Pressable>; })}
    <Note>{$t(K + 'own', 'Only from your own sales. Tap a product to write what came in.')}</Note></Card>;
}
