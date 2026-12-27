// My plan: what it is, what it costs, until when, cancel and take it back, change. Never behind the money switch: whoever has a plan can always see it and end it.
import { PrintBand } from '../components/MoneyTop';
import { ListLoading, EmptyNote } from '../components/ListStates';
import { payTitle } from '../lib/payShown';
import { t as $t, useConfig } from '../lib/config';
import { usePulled } from '../lib/usePulled';
import React, { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, LoadError, Screen, Section, Tag, useToast } from '../components/UI';
import { call, online } from '../lib/api';
import { checkout, useMoney } from './Money2';
import { MoneyHead, moneyPage } from '../components/MoneyTabs';
import { ChangeNow } from '../components/ChangeNow';
import { PaySaved } from '../components/PaySaved';
import { PlanSeats } from '../components/PlanSeats';
import { PlanPause } from '../components/PlanPause';
import { PlanGive } from '../components/PlanGive';
import { canCancel, appOf, canResume, cancelWords, changeWords, day, every, fill, historyWords, isSub, isTrial, offer, others, says, thisMonth, usedWords, type Plan, type Sub, type Use } from '../lib/myPlan';

/** R67: payments and receipts are the tabs beside this one (MoneyTabs), never a second list here. */
export const MyPlan = moneyPage('plan', PlanBody);
function PlanBody({ navigation }: any) {
  const money = useMoney('subscriptions', 'subscription'); const { toast, show } = useToast(); const alive = useRef(true); const [auto, setAuto] = useState(false);
  const [sub, setSub] = useState<Sub | null | undefined>(undefined); const [history, setHistory] = useState<{ kind: string; at: number }[]>([]); const [plans, setPlans] = useState<Plan[]>([]);
  const [err, setErr] = useState<string | null>(null); const [ask, setAsk] = useState<'cancel' | Plan | null>(null); const [busy, setBusy] = useState(false);
  const sumOn = useConfig(x => (x.cfg.features as any).callSummaryShare === true); const [sums, setSums] = useState<number | null>(null);
  const useOn = useConfig(x => (x.cfg.features as any).planUsage === true); const [use, setUse] = useState<{ items: Use[]; lose: Record<string, string[]> } | null>(null);      // planUsage (OFF): server plan_now.usage
  const loadUse = () => { if (useOn && online()) call<{ items: Use[]; lose: Record<string, string[]> }>('GET', '/me/plan-usage').then(r => alive.current && setUse(r)).catch(() => {}); };
  useEffect(loadUse, [useOn]);
  useEffect(() => { if (sumOn && online()) call<{ items: { at: number }[] }>('GET', '/me/call-summaries').then(r => alive.current && setSums(thisMonth(r.items.map(x => x.at), Date.now()))).catch(() => {}); }, [sumOn]);
  const load = async () => {
    if (!online()) { setErr('Sign in and connect to see your plan.'); return; }
    setErr(null);
    try { const r = await call<any>('GET', '/me/subscription'); if (!alive.current) return; if (r.subscription !== null && !isSub(r.subscription)) throw new Error('Your plan couldn’t be read. Try again.'); setSub(r.subscription); setHistory(Array.isArray(r.history) ? r.history : []); }
    catch (e: any) { if (alive.current) setErr(e.message); return; }
    if (money) call<Plan[]>('GET', '/money/plans').then(p => alive.current && setPlans(Array.isArray(p) ? p : [])).catch(() => {});
    loadUse();
  };
  usePulled(load);
  useEffect(() => { alive.current = true; load(); return () => { alive.current = false; }; }, []);
  const act = async (path: 'cancel' | 'resume' | 'change', body: any, done: (s: Sub) => string) => {
    if (busy) return; setBusy(true);
    try { const s = await (path === 'cancel' ? call<any>('POST', '/me/subscription/cancel', body) : path === 'resume' ? call<any>('POST', '/me/subscription/resume', body) : call<any>('POST', '/me/subscription/change', body)); if (!alive.current) return; if (isSub(s)) show(done(s)); setAsk(null); await load(); }
    catch (e: any) { if (alive.current) { show(e.message, 'err'); await load(); } } finally { if (alive.current) setBusy(false); }
  };
  const s = sub ?? null, w = s ? says(s, isTrial(history)) : null, plan = s ? plans.find(p => p.id === s.planId) : null, rest = s ? others(s, plans) : [], pay = s ? offer(s, money, Date.now(), plan) : null;
  const renewPrice = s && typeof (s.renewal as any)?.display === 'string' ? (s.renewal as any).display as string : s && !s.pendingPlan ? plan?.price?.display : undefined;
  return (
    <View style={{ flex: 1 }}><Screen>
      <MoneyHead />
      {err ? <LoadError msg={err} onRetry={load} /> : sub === undefined ? <ListLoading style={{ marginTop: 24 }} /> : !s || !w ? (<>
        <Text style={T.body}>{$t("app.screens.MyPlan.you_have_no_plan_everything_you_use_now_", "You have no plan. Everything you use now is free.")}</Text>
        {money ? <Btn title={$t("app.screens.MyPlan.see_the_plans", "See the plans")} style={{ marginTop: S.md }} onPress={() => navigation.navigate('BackstagePass')} /> : null}
        <PaySaved show={show} />
        <PlanPause changed={load} />
        <PlanGive changed={load} />
      </>) : (<>
        <Card>
          <PrintBand who={s.planName} />
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}><Text style={[T.h3, { flexShrink: 1 }]}>{s.planName}</Text><Tag label={w.title} />{plan?.module ? <Tag label={appOf(plan) === 'both' ? $t('app.screens.Money2.app_both', 'Glow and Hush') : appOf(plan) === 'glow' ? $t('app.screens.Money2.app_glow', 'Glow') : $t('app.screens.Money2.app_hush', 'Hush')} /> : null}</View>
          {plan?.price ? <Text style={[T.body, { marginTop: 4 }]}>{plan.price.display} {every(plan.period)}</Text> : null}
          <Text accessibilityLiveRegion="polite" style={[T.body, { marginTop: 8 }]}>{auto && s.status === 'active' ? $t('app.screens.MyPlan.renews_itself', 'Paid until {day}. It renews by itself, as you chose below.').replace('{day}', day(s.renewsAt)) : w.line}</Text>
          {s.pendingPlan ? <Text style={[T.small, { marginTop: 8 }]}>{$t("app.screens.MyPlan.chosen_for_your_next_payment", "Chosen for your next payment:")} {s.pendingPlan.name}.</Text> : null}
          {(s.entitlements?.perks ?? []).map(p => <Text key={p} style={[T.small, { marginTop: 4 }]}>• {p}</Text>)}
        </Card>
        <View style={{ gap: 8, marginTop: S.md }}>
          {pay?.line ? <Text style={T.small}>{$t("app.screens.MyPlan.next_payment", "Next payment:")} {pay.line}</Text> : null}
          {pay?.open ? <Btn title={renewPrice ? payTitle(renewPrice) : s.status === 'past_due' ? $t('app.MyPlan.pay_now', 'Pay now') : $t('app.MyPlan.renew', 'Renew')} disabled={busy} onPress={async () => { if (busy) return; setBusy(true); try { await checkout('/me/subscription/renew', pay.body, show); await load(); } finally { if (alive.current) setBusy(false); } }} /> : null}
          {canResume(s) ? <Btn title={$t("app.screens.MyPlan.keep_my_plan", "Keep my plan")} disabled={busy} onPress={() => act('resume', undefined, x => `Your plan goes on. Paid until ${day(x.renewsAt)}.`)} /> : null}
          {canCancel(s) && ask !== 'cancel' ? <Btn kind="ghost" title={$t("app.screens.MyPlan.cancel_my_plan", "Cancel my plan")} disabled={busy} onPress={() => setAsk('cancel')} /> : null}
          {ask === 'cancel' ? <Card><Text style={T.h3}>{$t("app.screens.MyPlan.cancel_your_plan", "Cancel your plan?")}</Text><Text style={[T.body, { marginVertical: 8 }]}>{cancelWords(s)}</Text>
            <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap' }}><Btn kind="danger" title={busy ? $t('app.MyPlan.cancelling', 'Cancelling…') : $t('app.MyPlan.yes_cancel', 'Yes, cancel')} disabled={busy} onPress={() => act('cancel', undefined, x => (x.cancelAtPeriodEnd ? `Cancelled. It goes on until ${day(x.renewsAt)}.` : 'Your plan has ended.'))} /><Btn kind="ghost" title={$t("app.screens.MyPlan.keep_it", "Keep it")} disabled={busy} onPress={() => setAsk(null)} /></View></Card> : null}
          <Btn kind="ghost" title={$t("app.screens.MyPlan.my_purchases_and_refunds", "My purchases and refunds")} onPress={() => navigation.navigate('RefundRequests')} />
        </View>
        <PaySaved show={show} onAuto={setAuto} />
        <PlanSeats />
        <PlanPause changed={load} />
        <PlanGive changed={load} />
        {rest.length ? <Section title={$t("app.screens.MyPlan.change_my_plan", "Change my plan")}>{rest.map(p => <Card key={p.id} style={{ marginBottom: 8 }}><Text style={T.h3}>{p.name}</Text><Text style={T.small}>{p.price!.display} {every(p.period)}</Text>
          {ask !== null && ask !== 'cancel' && ask.id === p.id ? <><Text style={[T.body, { marginVertical: 8 }]}>{changeWords(p, s)}</Text>{useOn && use?.lose[p.id]?.length ? <View accessible style={{ borderWidth: 1, borderColor: C.line, borderRadius: 12, padding: S.sm, marginBottom: 8 }}><Text style={[T.body, { fontWeight: '700' }]}>{$t('app.plan.you_lose', 'With this plan you no longer have')}</Text>{use.lose[p.id].map(x => <Text key={x} style={[T.small, { marginTop: 2 }]}>• {x}</Text>)}</View> : null}<ChangeNow planId={p.id} busy={busy} pay={(path, body) => checkout(path, body, show)} /><View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap' }}><Btn small title={busy ? $t('app.MyPlan.saving', 'Saving…') : $t('app.MyPlan.choose_it', 'Choose it')} disabled={busy} onPress={() => act('change', { planId: p.id }, () => `${p.name} from your next payment.`)} /><Btn small kind="ghost" title={$t("app.screens.MyPlan.back", "Back")} disabled={busy} onPress={() => setAsk(null)} /></View></>
            : <Btn small kind="ghost" title={$t("app.screens.MyPlan.choose", "Choose")} disabled={busy} style={{ marginTop: 8 }} onPress={() => setAsk(p)} />}</Card>)}</Section> : null}
        {history.some(h => historyWords(h.kind)) ? <Section title={$t("app.screens.MyPlan.what_happened", "What happened")}>{history.filter(h => historyWords(h.kind)).map((h, i) => <Text key={i} style={[T.small, { marginBottom: 4 }]}>{day(h.at)}: {historyWords(h.kind)}</Text>)}</Section> : null}
      </>)}
      {!err && (sums !== null || (useOn && use?.items.length)) ? <Section title={$t('app.screens.MyPlan.used_month', 'Used this month')}>{sums !== null ? <Text style={T.body}>{`${$t('app.chat.CallSummary.title', 'Call summaries')}: ${sums}`}</Text> : null}
        {useOn ? use?.items.map(x => <View key={x.key} style={{ marginTop: S.sm }} accessible accessibilityLabel={`${x.key === 'storage' ? $t('app.plan.use_storage', 'Storage') : $t('app.plan.use_edits', 'Automatic edits')}, ${usedWords(x, $t)}`}>
          <View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: 8 }}><Text style={T.body}>{x.key === 'storage' ? $t('app.plan.use_storage', 'Storage') : $t('app.plan.use_edits', 'Automatic edits')}</Text><Text style={[T.body, { fontWeight: '700' }]}>{usedWords(x, $t)}</Text></View>
          <View style={{ height: 8, borderRadius: 4, backgroundColor: C.line, marginTop: 4, overflow: 'hidden' }}><View style={{ height: 8, width: `${Math.round(fill(x) * 100)}%`, backgroundColor: fill(x) >= 0.9 ? C.danger : C.violet }} /></View>
          {!x.month ? <Text style={[T.small, { marginTop: 2 }]}>{$t('app.plan.use_all', 'All you keep, not only this month')}</Text> : null}</View>) : null}</Section> : null}
    </Screen>{toast}</View>
  );
}
