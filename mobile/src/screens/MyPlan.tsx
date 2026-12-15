// My plan: what it is, what it costs, until when, cancel and take it back, change. Never behind the money switch: whoever has a plan can always see it and end it.
import { t as $t, useConfig } from '../lib/config';
import { usePulled } from '../lib/usePulled';
import React, { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Header, LoadError, Screen, Section, Tag, useToast } from '../components/UI';
import { call, online } from '../lib/api';
import { checkout, useMoney } from './Money2';
import { ChangeNow } from '../components/ChangeNow';
import { PlanSeats } from '../components/PlanSeats';
import { PlanPause } from '../components/PlanPause';
import { canCancel, appOf, canResume, cancelWords, changeWords, day, every, historyWords, isSub, isTrial, offer, others, says, thisMonth, type Plan, type Sub } from '../lib/myPlan';

export function MyPlan({ navigation }: any) {
  const accessOn = useConfig(x => (x.cfg.features as any).access_v2 === true); const walletOn = useConfig(x => (x.cfg.features as any).wallet === true);   // R136
  const money = useMoney('subscriptions'); const { toast, show } = useToast(); const alive = useRef(true);
  const [sub, setSub] = useState<Sub | null | undefined>(undefined); const [history, setHistory] = useState<{ kind: string; at: number }[]>([]); const [plans, setPlans] = useState<Plan[]>([]);
  const [err, setErr] = useState<string | null>(null); const [ask, setAsk] = useState<'cancel' | Plan | null>(null); const [busy, setBusy] = useState(false);
  const sumOn = useConfig(x => (x.cfg.features as any).callSummaryShare === true); const [sums, setSums] = useState<number | null>(null);
  useEffect(() => { if (sumOn && online()) call<{ items: { at: number }[] }>('GET', '/me/call-summaries').then(r => alive.current && setSums(thisMonth(r.items.map(x => x.at), Date.now()))).catch(() => {}); }, [sumOn]);
  const load = async () => {
    if (!online()) { setErr('Sign in and connect to see your plan.'); return; }
    setErr(null);
    try { const r = await call<any>('GET', '/me/subscription'); if (!alive.current) return; if (r.subscription !== null && !isSub(r.subscription)) throw new Error('Your plan couldn’t be read. Try again.'); setSub(r.subscription); setHistory(Array.isArray(r.history) ? r.history : []); }
    catch (e: any) { if (alive.current) setErr(e.message); return; }
    if (money) call<Plan[]>('GET', '/money/plans').then(p => alive.current && setPlans(Array.isArray(p) ? p : [])).catch(() => {});
  };
  usePulled(load);
  useEffect(() => { alive.current = true; load(); return () => { alive.current = false; }; }, []);
  const act = async (path: 'cancel' | 'resume' | 'change', body: any, done: (s: Sub) => string) => {
    if (busy) return; setBusy(true);
    try { const s = await (path === 'cancel' ? call<any>('POST', '/me/subscription/cancel', body) : path === 'resume' ? call<any>('POST', '/me/subscription/resume', body) : call<any>('POST', '/me/subscription/change', body)); if (!alive.current) return; if (isSub(s)) show(done(s)); setAsk(null); await load(); }
    catch (e: any) { if (alive.current) { show(e.message, 'err'); await load(); } } finally { if (alive.current) setBusy(false); }
  };
  const s = sub ?? null, w = s ? says(s, isTrial(history)) : null, plan = s ? plans.find(p => p.id === s.planId) : null, rest = s ? others(s, plans) : [], pay = s ? offer(s, money, Date.now(), plan) : null;
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.MyPlan.my_plan", "My plan")} />
      {err ? <LoadError msg={err} onRetry={load} /> : sub === undefined ? <ActivityIndicator color={C.violet} style={{ marginTop: 24 }} /> : !s || !w ? (<>
        <Text style={T.body}>{$t("app.screens.MyPlan.you_have_no_plan_everything_you_use_now_", "You have no plan. Everything you use now is free.")}</Text>
        {money ? <Btn title={$t("app.screens.MyPlan.see_the_plans", "See the plans")} style={{ marginTop: S.md }} onPress={() => navigation.navigate('BackstagePass')} /> : null}
        <PlanPause changed={load} />
      </>) : (<>
        <Card>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}><Text style={[T.h3, { flexShrink: 1 }]}>{s.planName}</Text><Tag label={w.title} />{plan?.module ? <Tag label={appOf(plan) === 'both' ? $t('app.screens.Money2.app_both', 'Glow and Hush') : appOf(plan) === 'glow' ? $t('app.screens.Money2.app_glow', 'Glow') : $t('app.screens.Money2.app_hush', 'Hush')} /> : null}</View>
          {plan?.price ? <Text style={[T.body, { marginTop: 4 }]}>{plan.price.display} {every(plan.period)}</Text> : null}
          <Text accessibilityLiveRegion="polite" style={[T.body, { marginTop: 8 }]}>{w.line}</Text>
          {s.pendingPlan ? <Text style={[T.small, { marginTop: 8 }]}>{$t("app.screens.MyPlan.chosen_for_your_next_payment", "Chosen for your next payment:")} {s.pendingPlan.name}.</Text> : null}
          {(s.entitlements?.perks ?? []).map(p => <Text key={p} style={[T.small, { marginTop: 4 }]}>• {p}</Text>)}
        </Card>
        <View style={{ gap: 8, marginTop: S.md }}>
          {pay?.line ? <Text style={T.small}>{$t("app.screens.MyPlan.next_payment", "Next payment:")} {pay.line}</Text> : null}
          {pay?.open ? <Btn title={s.status === 'past_due' ? 'Pay now' : 'Renew'} disabled={busy} onPress={async () => { if (busy) return; setBusy(true); try { await checkout('/me/subscription/renew', pay.body, show); await load(); } finally { if (alive.current) setBusy(false); } }} /> : null}
          {canResume(s) ? <Btn title={$t("app.screens.MyPlan.keep_my_plan", "Keep my plan")} disabled={busy} onPress={() => act('resume', undefined, x => `Your plan goes on. Paid until ${day(x.renewsAt)}.`)} /> : null}
          {canCancel(s) && ask !== 'cancel' ? <Btn kind="ghost" title={$t("app.screens.MyPlan.cancel_my_plan", "Cancel my plan")} disabled={busy} onPress={() => setAsk('cancel')} /> : null}
          {ask === 'cancel' ? <Card><Text style={T.h3}>{$t("app.screens.MyPlan.cancel_your_plan", "Cancel your plan?")}</Text><Text style={[T.body, { marginVertical: 8 }]}>{cancelWords(s)}</Text>
            <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap' }}><Btn kind="danger" title={busy ? 'Cancelling…' : 'Yes, cancel'} disabled={busy} onPress={() => act('cancel', undefined, x => (x.cancelAtPeriodEnd ? `Cancelled. It goes on until ${day(x.renewsAt)}.` : 'Your plan has ended.'))} /><Btn kind="ghost" title={$t("app.screens.MyPlan.keep_it", "Keep it")} disabled={busy} onPress={() => setAsk(null)} /></View></Card> : null}
          <Btn kind="ghost" title={$t("app.screens.MyPlan.my_purchases_and_refunds", "My purchases and refunds")} onPress={() => navigation.navigate('RefundRequests')} />
        </View>
        <PlanSeats />
        <PlanPause changed={load} />
        {rest.length ? <Section title={$t("app.screens.MyPlan.change_my_plan", "Change my plan")}>{rest.map(p => <Card key={p.id} style={{ marginBottom: 8 }}><Text style={T.h3}>{p.name}</Text><Text style={T.small}>{p.price!.display} {every(p.period)}</Text>
          {ask !== null && ask !== 'cancel' && ask.id === p.id ? <><Text style={[T.body, { marginVertical: 8 }]}>{changeWords(p, s)}</Text><ChangeNow planId={p.id} busy={busy} pay={(path, body) => checkout(path, body, show)} /><View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap' }}><Btn small title={busy ? 'Saving…' : 'Choose it'} disabled={busy} onPress={() => act('change', { planId: p.id }, () => `${p.name} from your next payment.`)} /><Btn small kind="ghost" title={$t("app.screens.MyPlan.back", "Back")} disabled={busy} onPress={() => setAsk(null)} /></View></>
            : <Btn small kind="ghost" title={$t("app.screens.MyPlan.choose", "Choose")} disabled={busy} style={{ marginTop: 8 }} onPress={() => setAsk(p)} />}</Card>)}</Section> : null}
        {history.some(h => historyWords(h.kind)) ? <Section title={$t("app.screens.MyPlan.what_happened", "What happened")}>{history.filter(h => historyWords(h.kind)).map((h, i) => <Text key={i} style={[T.small, { marginBottom: 4 }]}>{day(h.at)}: {historyWords(h.kind)}</Text>)}</Section> : null}
      </>)}
      {!err && sums !== null ? <Section title={$t('app.screens.MyPlan.used_month', 'Used this month')}><Text style={T.body}>{`${$t('app.chat.CallSummary.title', 'Call summaries')}: ${sums}`}</Text></Section> : null}
      {/* R67: payment history is the Payments screen (the orders list); receipts: MyReceipts (/me/invoices) */}
      {!err ? <Btn kind="ghost" title={$t("app.screens.MyPlan.my_payments", "My payments")} style={{ marginTop: S.md }} onPress={() => navigation.navigate('Payments')} /> : null}
      {!err ? <Btn kind="ghost" title={$t("app.screens.MyPlan.my_receipts", "My receipts")} style={{ marginTop: S.sm }} onPress={() => navigation.navigate('MyReceipts')} /> : null}
      {accessOn ? <Btn kind="ghost" title="My access" style={{ marginTop: S.sm }} onPress={() => navigation.navigate('MyAccess')} /> : null}
      {walletOn ? <Btn kind="ghost" title="Wallet" style={{ marginTop: S.sm }} onPress={() => navigation.navigate('Wallet')} /> : null}
    </Screen>{toast}</View>
  );
}
