// More people on a plan at the steps staff typed (planSeatSteps, OFF): the number and its price before buying, and the number for the next payment. The server counts every price (plan_seats.py).
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { call, online } from '../lib/api';
import { t as $t } from '../lib/config';
import { payTitle } from '../lib/payShown';
import { fits, isMore, isSeatQuote, nextOf, span, within, type MoreSeats, type SeatQuote, type SeatsMine } from '../lib/planSeats';
import { sayWith } from '../lib/sayWith';
import { CountStep } from '../shop/ShopLook';
import { Btn, Card, Field } from './UI';
import { PartsOffer } from './PayParts';

const K = 'app.components.MorePeople.';
function Count({ value, most, onChange }: { value: number; most: number; onChange: (n: number) => void }) {
  return <CountStep value={value} least={0} most={most} less={$t(K + 'fewer', 'One person fewer')} more={$t(K + 'one_more', 'One person more')} onChange={n => onChange(within(n, most))}>
    <Field label={sayWith($t(K + 'number', 'How many more people, up to {x}'), most)} value={String(value)} onChangeText={v => onChange(within(Number(v.replace(/\D/g, '')), most))} keyboardType="number-pad" maxLength={3} /></CountStep>;
}
const Steps = ({ m }: { m: MoreSeats }) => <View style={{ marginVertical: 8, gap: 4 }}>
  {m.steps.map(s => <View key={s.from} accessible style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', gap: 8 }}><Text style={T.small}>{sayWith($t(K + 'step', 'Person {x}'), span(s, $t(K + 'span', '{a} to {b}')))}</Text><Text style={T.small}>{sayWith($t(K + 'each', '{x} for each'), s.price.display)}</Text></View>)}
  {m.steps.length > 1 ? <Text style={T.small}>{m.kind === 'volume' ? $t(K + 'volume', 'The price of the step you reach counts for all of them.') : $t(K + 'inside', 'Each price counts for the people inside its step.')}</Text> : null}</View>;

/** The buying part of a plan's card. children: how it is bought without more people, as before. */
export function MorePeople({ planId, more, buy, show, children }: { planId: string; more: unknown; buy: (body: object) => unknown; show: (m: string, k?: 'ok' | 'err') => void; children: React.ReactElement }) {
  const [n, setN] = useState(0); const [open, setOpen] = useState(false); const [q, setQ] = useState<SeatQuote | null>(null); const [err, setErr] = useState(''); const [busy, setBusy] = useState(false); const going = useRef(false); const [turn, setTurn] = useState(0);
  const can = isMore(more);
  useEffect(() => { let live = true; setErr(''); if (!can || !n || !online()) return; const t = setTimeout(() => { call<any>('GET', `/money/plans/${encodeURIComponent(planId)}/seats?extra=${n}`).then(r => { if (live && isSeatQuote(r)) setQ(r); }).catch((e: any) => { if (live) setErr(e?.message ?? $t('app.components.PlanBuy.did_not_work', "That didn't work. Try again.")); }); }, 300); return () => { live = false; clearTimeout(t); }; }, [can, n, planId, turn]);
  if (!can) return children;
  const now = fits(q, n) ? q : null, body = { planId, seats: n, amount: now?.amount };
  const go = async () => { if (going.current || !now) return; going.current = true; setBusy(true); try { await buy(body); } finally { going.current = false; setBusy(false); setTurn(x => x + 1); } };
  return <>{open && n > 0 ? null : children}
    {!open ? <Btn small kind="ghost" style={{ marginTop: S.sm }} title={$t(K + 'add', 'Add more people')} onPress={() => setOpen(true)} /> : <Card style={{ marginTop: S.sm }}>
      <Text style={T.h3} accessibilityRole="header">{$t(K + 'title', 'More people on this plan')}</Text>
      {more.included ? <Text style={T.small}>{sayWith($t(K + 'inside_plan', 'In the plan already: {x}'), more.included)}</Text> : null}
      <Steps m={more} /><Count value={n} most={more.most} onChange={setN} />
      {n ? <><Text accessibilityLiveRegion="polite" style={[T.body, { marginVertical: 8 }]}>{now ? sayWith($t(K + 'cost', '{x} more people: {y}'), n, now.seats.display) : err ? '' : $t(K + 'counting', 'Counting the price…')}</Text>
        <Btn title={now ? payTitle(now.display) : '…'} disabled={busy || !now} onPress={() => void go()} />
        {now ? <PartsOffer kind="subscription" amount={now.amount} path="/money/subscribe" body={body} show={show} /> : null}</> : null}
      {err ? <><Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginTop: 8 }]}>{err}</Text><Btn small kind="ghost" title={$t('app.screens.Money2.try_again', 'Try again')} onPress={() => setTurn(x => x + 1)} /></> : null}
      <Btn small kind="ghost" style={{ marginTop: S.sm }} title={$t(K + 'without', 'Without more people')} onPress={() => { setN(0); setOpen(false); }} /></Card>}</>;
}

/** On My plan: the number that counts from the next payment. */
export function NextPeople({ mine, busy, save }: { mine: SeatsMine; busy: boolean; save: (n: number) => unknown }) {
  const was = nextOf(mine); const [n, setN] = useState(was); useEffect(() => setN(was), [was]);
  return <View style={{ marginTop: S.md, gap: S.sm }}>
    <Text style={T.body}>{sayWith($t(K + 'bought', 'Bought for more people: {x}'), mine.extra)}{mine.next !== null ? ` ${sayWith($t(K + 'then', 'From your next payment: {x}'), mine.next)}` : ''}</Text>
    <Count value={n} most={mine.most} onChange={setN} />
    <Text style={T.small}>{$t(K + 'rule', 'The number changes with your next payment. Nothing is taken now.')}</Text>
    {n !== was ? <Btn small disabled={busy} title={$t(K + 'save', 'Keep this number')} onPress={() => save(n)} /> : null}</View>;
}
