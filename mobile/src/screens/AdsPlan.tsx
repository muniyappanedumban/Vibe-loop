// Ads Manager by plan (owner 17 Dec, REST_23 Z; features.adsManagerPlan, OFF): the page before the paid tools, the same plan for the app and the website.
// The plans, the price and the payment are the ones of Business plans (/money/plans, /money/subscribe); only the server says whether the tools are open.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AppState, Linking, View } from 'react-native';
import { Btn, Header, LoadState, Row, Screen, useToast } from '../components/UI';
import { Card } from '../components/CompactCard';
import { Text } from './rjiKit';
import { PlanBuy } from '../components/PlanBuy';
import { MorePeople } from '../components/MorePeople';
import { PartsOffer } from '../components/PayParts';
import { call } from '../lib/api';
import { useConfig, t as $t } from '../lib/config';
import { Fx, useMotion } from '../lib/motion';
import { closed, lookOf, type AdsPlan as P } from '../lib/adsPlan';
import { C, S, T } from '../theme/tokens';
import { usePayShown } from '../lib/payShown';
import { openPaymentResult } from '../lib/payResult';
import { paySay, payTitle, phaseOf } from '../lib/paySay';
import { inr } from '../lib/locale';
import { checkout } from './Money2';
import { date } from '../lib/locale';

const K = 'app.screens.AdsPlan.';
const dayOf = (at: number) => date(new Date(at), { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'Asia/Kolkata' });

/** Asked only while the switch is on, and again when the app comes back from the payment page. */
export function useAdsPlan() {
  const on = useConfig(x => (x.cfg.features as any)?.adsManagerPlan === true);
  const [p, setP] = useState<P | null>(null), [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { if (!on) return; setErr(null); call<P>('GET', '/business/ads-plan').then(setP, e => setErr(e?.message ?? $t(K + 'noload', 'Could not load'))); }, [on]);
  useEffect(load, [load]);
  useEffect(() => { const s = AppState.addEventListener('change', x => { if (x === 'active') load(); }); return () => s.remove(); }, [load]);
  return { on, p: on ? p : null, err, load };
}

/** Round a paid tool: the plan page stands in front of it until the server says the tools are open. */
export function NeedsAdsPlan({ children, navigation }: { children: React.ReactNode; navigation: any }) {
  const a = useAdsPlan(); const was = useRef(false); if (closed(a.p)) was.current = true;
  const [go, setGo] = useState(false);
  return was.current && !go ? <Page a={a} navigation={navigation} next={() => setGo(true)} /> : <>{children}</>;
}

/** One line on the Ads Manager page: open until when, or what is needed. Nothing while the switch is off. */
export function AdsPlanLine({ navigation }: { navigation: any }) {
  const { p } = useAdsPlan(); if (!p?.on || (p.open && p.why !== 'plan' && !p.pausedAds)) return null;
  const sub = p.open ? (p.until ? $t(K + 'until', 'Open until {d}, here and on the website').replace('{d}', dayOf(p.until)) : $t(K + 'isopen', 'Here and on the website')) : $t(K + 'need', 'Making and changing ads needs a plan');
  return <Card style={{ marginBottom: S.md }}><Row icon={p.open ? 'check' : 'lock'} title={$t(K + 'title', 'Ads Manager plan')} sub={p.pausedAds ? `${sub}. ${$t(K + 'paused', 'Paused ads: {n}').replace('{n}', String(p.pausedAds))}` : sub} onPress={() => navigation.navigate('AdsPlan')} /></Card>;
}

export function AdsPlan({ navigation }: any) {
  const a = useAdsPlan(); const was = useRef(false); if (closed(a.p)) was.current = true;
  return <Page a={a} navigation={navigation} wasClosed={was.current} next={() => navigation.navigate('BusinessCampaignNew')} />;
}

function Page({ a, navigation, next, wasClosed = true }: { a: ReturnType<typeof useAdsPlan>; navigation: any; next: () => void; wasClosed?: boolean }) {
  const { p, err, load, on } = a; const { toast, show } = useToast(); const look = lookOf(p, wasClosed); const mo = useMotion('glow.wallet_top_up'); const pay = usePayShown('subscription');
  const head = <Header title={$t(K + 'title', 'Ads Manager plan')} sub={$t(K + 'one', 'One plan for the app and the website')} />;
  if (!on) return <Screen>{head}<Card><Text style={T.body}>{$t(K + 'off', 'No plan is needed right now. All your tools are open.')}</Text></Card></Screen>;
  if (!p) return <Screen>{head}<LoadState loading={!err} err={err} onRetry={load} /></Screen>;
  const w = p.waiting, ph = w?.phase && w.phase !== 'unpaid' ? phaseOf(w) : null;
  const gives = [$t(K + 'g1', 'Make and change campaigns'), $t(K + 'g2', 'Pictures, test ads and measuring'), $t(K + 'g3', 'Use the same sign-in on the website')];
  return <View style={{ flex: 1 }}><Screen>{head}
    {look === 'open' || look === 'done' ? <>
      <Fx on={mo} kind="pop" trigger={look === 'done' ? 1 : 0}><Card style={{ alignItems: 'center', paddingVertical: S.xl }}>
        <Row icon="check" title={look === 'done' ? $t(K + 'done', 'Ads Manager is open') : $t(K + 'open', 'Your tools are open')} sub={p.until ? $t(K + 'until', 'Open until {d}, here and on the website').replace('{d}', dayOf(p.until)) : $t(K + 'isopen', 'Here and on the website')} /></Card></Fx>
      {p.pausedAds ? <Card style={{ marginTop: S.md }}><Text style={T.body}>{$t(K + 'restart', 'Your paused ads wait for you. Open each one and start it again.')}</Text></Card> : null}
      <Btn title={$t(K + 'make', 'Make a campaign')} icon="plus" onPress={next} style={{ marginTop: S.md }} />
    </> : <>
      <Card>{gives.map(g => <Row key={g} icon="check" title={g} />)}</Card>
      {pay ? <Text style={[T.small, { marginTop: S.md }]}>{$t(K + 'apart', 'This pays for the tools only. The money for your ads stays in your ad wallet.')}</Text> : null}
      {p.pausedAds ? <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'paused', 'Paused ads: {n}').replace('{n}', String(p.pausedAds))}</Text> : null}
      {look === 'team' ? <Card style={{ marginTop: S.md }}><Text style={T.body}>{$t(K + 'team', 'The owner of this business takes the plan. Then it is open for the whole team.')}</Text></Card> : null}
      {look === 'waiting' && w ? <Card style={{ marginTop: S.md }}><Text style={T.h3}>{ph ? payTitle(ph, $t) : $t(K + 'waiting', 'Your payment isn’t finished')}</Text>
        <Text style={T.small}>{ph ? paySay({ id: w.orderId, amount: w.amount ?? 0, phase: ph }, $t, inr) : $t(K + 'waiting_sub', 'If you have paid, it opens by itself when the bank confirms it. You never pay twice.')}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}><Btn small title={w.payUrl ? $t(K + 'goon', 'Go on with the payment') : $t(K + 'see', 'Open this payment')} onPress={() => { if (w.payUrl) void Linking.openURL(w.payUrl); else openPaymentResult(w.orderId); }} />{w.payUrl ? <Btn small kind="ghost" title={$t(K + 'see_it', 'See this payment')} onPress={() => openPaymentResult(w.orderId)} /> : null}<Btn small kind="ghost" title={$t(K + 'look', 'Look again')} onPress={load} /></View>
        {w.canCancel ? <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'want_other', 'Want another plan? Open this payment and cancel it first.')}</Text> : null}</Card> : null}
      {look === 'ask' && !pay ? <Card style={{ marginTop: S.md }}><Text style={T.body}>{$t(K + 'nothing', 'There is nothing to choose here right now. Your campaigns stay as they are.')}</Text></Card> : null}
      {look === 'ask' && pay ? <>
        {p.replaces ? <Card style={{ marginTop: S.md }}><Text style={[T.body, { color: C.ink }]}>{$t(K + 'replaces', 'You can have one plan at a time. This one takes the place of {x}.').replace('{x}', p.replaces)}</Text></Card> : null}
        {p.plans.map(o => <Card key={o.id} style={{ marginTop: S.md }}><Text style={T.h3}>{o.name}</Text>
          <Text style={T.h2}>{o.price.display}<Text style={T.small}> / {o.period}</Text></Text>
          {o.price.gstIncluded ? <Text style={T.small}>{$t(K + 'gst', 'GST inside: ₹{a} ({p}%)').replace('{a}', (o.price.gstIncluded / 100).toFixed(2)).replace('{p}', String(o.price.gstPercent))}</Text> : null}
          {o.perks.map(x => <Text key={x} style={[T.small, { marginTop: 4 }]}>{x}</Text>)}
          <MorePeople planId={o.id} more={o.moreSeats} show={show} buy={b => checkout('/money/subscribe', b, show).then(load)}><><PlanBuy planId={o.id} price={o.price.display} onBuy={b => { void checkout('/money/subscribe', b, show).then(load); }} /><PartsOffer kind="subscription" amount={o.price.amount} path="/money/subscribe" body={{ planId: o.id }} show={show} /></></MorePeople></Card>)}
      </> : null}
      <Btn kind="ghost" title={$t(K + 'free', 'Your campaigns, results and bills')} onPress={() => navigation.navigate('Business')} style={{ marginTop: S.md }} />
      <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'always', 'Looking, pausing and stopping are always open, without a plan.')}</Text>
    </>}
  </Screen>{toast}</View>;
}
