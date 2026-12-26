// The choice between a month, three months and a year (planLengths, OFF) for every plan page, and the My Day plan, which had no way to be bought in the app.
import React, { useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Segmented } from './UI';
import { call } from '../lib/api';
import { t as $t } from '../lib/config';
import { inr } from '../lib/locale';
import { payTitle, usePayShown } from '../lib/payShown';
import { dayPrices, type Long } from '../lib/planLengths';
import { PartsOffer } from './PayParts';
import { checkout, PayLabel, PayMethods } from '../screens/Money2';

const K = 'app.components.PlanLong.';
export const longWord = (l: Long): string => (l === 'month' ? $t(K + 'month', 'Month') : l === 'quarter' ? $t(K + 'quarter', '3 months') : $t(K + 'year', 'Year'));
/** "for a month" beside a price. */
export const longFor = (l: Long): string => (l === 'month' ? $t(K + 'for_month', 'for a month') : l === 'quarter' ? $t(K + 'for_quarter', 'for 3 months') : $t(K + 'for_year', 'for a year'));
export function LongPick({ longs, value, onChange }: { longs: Long[]; value: Long; onChange: (l: Long) => void }) {
  return longs.length < 2 ? null : <Segmented options={longs.map(key => ({ key, label: longWord(key) }))} value={value} onChange={onChange} style={{ marginBottom: S.md }} />;
}

export type DayPlan = { on?: boolean; month?: number; quarter?: number; year?: number; trialDays?: number; discountPct?: number; mine?: { until: number | null; source: string } | null; trialUsed?: boolean };
/** Shown under a part of My Day that is closed for want of a plan, or whose free uses are over. Prices are the admin's; nothing renews by itself. */
export function MyDayPlan({ plan, adult, part, price, saved, show }: { plan?: DayPlan; adult: boolean; part?: string; price?: number; saved: () => void; show: (m: string, k?: 'ok' | 'err') => void }) {
  const open = usePayShown('myday'), going = useRef(false), [busy, setBusy] = useState(false); const list = plan?.on ? dayPrices(plan) : [], day = part && price && price > 0 ? price : 0;
  if (!open || !adult || plan?.mine || (!list.length && !day)) return null;
  const run = async (f: () => Promise<unknown>) => { if (going.current) return; going.current = true; setBusy(true); try { await f(); } finally { going.current = false; setBusy(false); } };
  const buy = (body: object) => run(() => checkout('/myday/subscribe', body, show));
  const trial = () => run(() => call('POST', '/myday/trial').then(() => { show($t(K + 'trial_on', 'Your free days have started')); saved(); }).catch((e: any) => show(e.message, 'err')));
  return <Card style={{ marginBottom: S.md, gap: S.sm }}>
    <Text style={T.h3}>{list.length ? $t(K + 'my_day', 'The My Day plan') : $t(K + 'today', 'This part for today')}</Text>
    <Text style={T.body}>{list.length ? $t(K + 'all_parts', 'Every part of My Day is open while you have it. Nothing renews by itself.') : $t(K + 'one_day', 'Opens this part until tomorrow. Nothing renews by itself.')}</Text>
    <PayLabel /><PayMethods kind="myday" />
    <View style={{ gap: S.sm }}>{list.map(x => <Btn key={x.long} disabled={busy} title={`${payTitle(inr(x.amount))} ${longFor(x.long)}`} kind={x.long === list[0].long ? undefined : 'ghost'} onPress={() => buy({ what: 'plan', period: x.long })} />)}
      {day ? <Btn kind="ghost" disabled={busy} title={`${payTitle(inr(day))} ${$t(K + 'for_today', 'for this part, one day')}`} onPress={() => buy({ what: 'part', part })} /> : null}
      {list.length && plan?.trialDays && !plan.trialUsed ? <Btn kind="ghost" disabled={busy} title={$t(K + 'try', 'Try it free for {n} days').replace('{n}', String(plan.trialDays))} onPress={trial} /> : null}</View>
    {list.length ? <PartsOffer kind="myday" amount={list[list.length - 1].amount} path="/myday/subscribe" body={{ what: 'plan', period: list[list.length - 1].long }} show={show} /> : null}</Card>;
}
