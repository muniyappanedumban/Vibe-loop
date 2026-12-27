// My money (server shop_pay.driver_money): what each finished job brings, when it comes and what was sent. It asks no switch: earned money is always shown.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { Card, Chip, Header, LoadState, Row, Screen } from '../components/UI';
import { call } from '../lib/api';
import { rupeeText } from '../lib/applyFee';
import { t as $t } from '../lib/config';
import { S, T } from '../theme/tokens';
import { date } from '../lib/locale';
import { MoneySends } from './MoneySends';

const K = 'app.shop.Money.';
type Line = { id: string; job: string; at: number; earned: number | null; comes: number; state: string; reference: string };
type Money = { items: Line[]; ready: number; coming: number; sent: number; cash?: number };
const day = (t: number) => date(new Date(t), { day: 'numeric', month: 'short', timeZone: 'Asia/Kolkata' });
const today = () => new Date(Date.now() + 19_800_000).toISOString().slice(0, 10);
export function ShopDriverMoney() {
  const [kind, setKind] = useState<'week' | 'month' | 'year'>('month'), [d, setD] = useState<Money | null>(null), [err, setErr] = useState<string | null>(null); const n = useRef(0);
  const load = useCallback(() => { const k = ++n.current; setErr(null); call<Money>('GET', `/shop/driver/money?kind=${kind}&day=${today()}`).then(v => { if (k === n.current) setD(v); }).catch(e => { if (k === n.current) setErr(e?.message ?? 'Try again'); }); }, [kind]); useEffect(() => { setD(null); load(); }, [load]);
  const word = (l: Line) => (l.state === 'Sent' ? $t(K + 'sent_ref', 'Sent, reference {r}').replace('{r}', l.reference) : l.state === 'Coming' ? $t(K + 'comes', 'Comes after {d}').replace('{d}', day(l.comes)) : l.state === 'Ready' ? $t(K + 'ready_one', 'Ready, it is sent next') : l.state === 'Not set' ? $t(K + 'not_set', 'The amount is not set yet') : $t(K + 'complaint', 'Waits until a complaint is decided'));
  return <Screen><Header title={$t(K + 'delivery', 'My delivery money')} sub={$t(K + 'sub', 'From finished jobs')} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, marginBottom: S.sm }}>{([['week', $t(K + 'week', 'This week')], ['month', $t(K + 'month', 'This month')], ['year', $t(K + 'year', 'This year')]] as const).map(([k, name]) => <Chip key={k} label={name} active={k === kind} onPress={() => setKind(k)} />)}</View>
    {!d ? <LoadState loading={!err} err={err} onRetry={load} /> : <><Card style={{ marginBottom: S.sm }}>{([['clock', $t(K + 'coming', 'Coming'), d.coming], ['cash', $t(K + 'ready', 'Ready to be sent'), d.ready], ['check', $t(K + 'sent', 'Sent to your bank'), d.sent]] as const).map(([icon, name, v]) => <Row key={icon} icon={icon} title={name} right={<Text style={T.h3}>{rupeeText(v)}</Text>} />)}
        {d.cash ? <Row icon="undo" title={$t(K + 'cash_us', 'LoopVib cash you have')} sub={$t(K + 'cash_us_sub', 'From cash orders. Hand it over to LoopVib')} right={<Text style={T.h3}>{rupeeText(d.cash)}</Text>} /> : null}</Card>
      <Card>{d.items.length ? [...d.items].reverse().slice(0, 200).map(l => <Row key={l.id} icon={l.state === 'Sent' ? 'check' : 'clock'} title={`${day(l.at)}, ${l.job}`} sub={word(l)} right={l.earned == null ? undefined : <Text style={T.body}>{rupeeText(l.earned)}</Text>} />) : <Text style={T.body}>{$t(K + 'none', 'No finished jobs in this time.')}</Text>}</Card><MoneySends path="/shop/driver/money" /></>}</Screen>;
}
