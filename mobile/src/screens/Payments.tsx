import { PayCard, PayRing, useMoneyTop } from '../components/MoneyTop';
import { vfs, vsp } from '../theme/tokens';
import { linkInk } from '../lib/linkInk';
import { sectionOn } from '../lib/sectionSwitches';
import { usePayShown } from '../lib/payShown';
import { PAY_KINDS } from '../lib/payKinds';
import { noGreen } from '../theme/skylineTheme';
import { SkyGlyph } from '../components/SkyGlyph';
import { t as $t, useConfig, useSwitch } from '../lib/config';
import { useMoneyLook } from '../lib/moneyLook';
import { usePulled } from '../lib/usePulled';
import { ListSkeleton } from '../lib/motion';
// EM-17-110/111/113 · My payments: history, the result after checkout (pending / paid / failed + retry) and receipt.
// Status always comes from the server (/me/orders): an order is paid only after the verified provider webhook,
// never because the app came back from the checkout page. Retry re-opens the SAME order — no second charge.
import { RupeeSpinner, Stamp, Shake, Slide, Pop, Steps } from '../lib/motionKit';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { View, Text, Linking, ActivityIndicator, AppState } from 'react-native';
import { C, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Row, useToast } from '../components/UI';
import { MoneyHead, moneyPage, useMoneyTab } from '../components/MoneyTabs';
import { call, online } from '../lib/api';
import { MoreRows } from '../components/ShowMore';
import { AccountAccess } from '../components/AccountAccess';
import { CancelPay, DirectPay, PayProblem, type Direct } from '../components/DirectPay';
import { PartsCard } from '../components/PayParts';
import { useFiles } from '../components/useFiles';
import { downloadFile } from '../lib/downloadPdf';
import { payShort, paySay, payTitle, phaseOf, startsAgain, stillOpen, wasPaid, wentWrong, type Phase } from '../lib/paySay';
import { dateTime, rupees } from '../lib/locale';

type Order = { parts?: unknown; direct?: Direct; canCancel?: boolean; id: string; kind: string; label: string; amount: number; currency: string; status: 'pending' | 'paid' | 'failed' | 'refunded' | 'cancelled' | 'expired';
  testMode: boolean; at: number; paidAt: number | null; canRetry: boolean; restartRoute: string | null; restartParams?: { id: string } | null; providerRef?: string | null; note?: string;
  /** what became of it (pay_words.py), and what went back or is on its way back */ phase?: Phase; word?: string; title?: string; say?: string; back?: { done: number; coming: number }; credits?: boolean; statusNote?: string | null; receipt?: { number: string; paidTotal: number; isTaxInvoice: boolean } | null; support?: string; /** the page of the same order, and who still has to say yes */ open?: { route: string; params: Record<string, string>; waits: 'store' | 'driver' | 'helper' | 'creator' | null } | null };

const inr = (p: number) => rupees(p);
const when = (ms?: number | null) => ms ? dateTime(new Date(ms), { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }) + ' IST' : '—';
const TONE: Record<Order['status'], string> = { pending: C.inkSoft, paid: C.money, failed: C.danger, refunded: C.inkSoft, cancelled: C.inkSoft, expired: C.inkSoft };

export { openPaymentResult } from '../lib/payResult';

const ORDERS = '/me/orders?limit=50';
export const Payments = moneyPage('payments', PaymentsBody);
function PaymentsBody({ navigation }: any) {
  const { go } = useMoneyTab(); const loop = useMoneyTop(); const ml = useMoneyLook(); const sells = usePayShown('product'); const planKind = usePayShown('subscription'); const anyKind = usePayShown(PAY_KINDS); const plans = useConfig(s => s.cfg.features.money === true && s.cfg.features.subscriptions === true) && planKind;
  const [d, setD] = useState<{ orders: Order[]; next?: number | null } | null>(null); const rows = d?.orders; const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { setErr(null); if (!online()) { setErr($t('app.screens.Payments.offline', 'You’re offline. Connect and try again.')); return; }
    call<{ orders: Order[]; next?: number | null }>('GET', ORDERS).then(setD).catch(e => setErr(e.message)); }, []);
  usePulled(() => load());
  useEffect(() => { load(); }, [load]); const many = `${rows?.length ?? 0}${d?.next ? '+' : ''}`;
  const row = (o: Order) => { const p = phaseOf(o); if (loop) return <PayCard key={o.id} who={o.label} title={o.label} sub={`${payShort(p, $t)}${o.testMode ? `, ${$t('app.screens.Payments.test', 'test')}` : ''}, ${when(o.at)}`} amount={inr(o.amount)} onPress={() => navigation.navigate('PaymentResult', { orderId: o.id })} />; return <Row key={o.id} icon={p === 'paid' || p === 'part_back' ? 'check' : p === 'failed' || p === 'cancelled' ? 'close' : 'cash'} title={`${o.label} · ${inr(o.amount)}`}
    sub={`${payShort(p, $t)}${o.testMode ? ` · ${$t('app.screens.Payments.test', 'test')}` : ''} · ${when(o.at)}`} onPress={() => navigation.navigate('PaymentResult', { orderId: o.id })} />; };
  return (
    <Screen>
      <MoneyHead sub={$t("app.screens.Payments.everything_you_paid_for_on_vibeloop", "Everything you paid for on LoopVib")} right={rows?.length ? <Pop motionKey="glow.cart_badge" trigger={rows.length}><Text style={{ fontWeight: '800', color: linkInk() }} accessibilityLabel={`${many} payments`}>{many}</Text></Pop> : undefined} />
      <AccountAccess />
      {err ? <Card><Text style={[T.body, { color: C.danger }]} accessibilityRole="alert">{err}</Text><Btn small kind="ghost" title={$t("app.screens.Payments.try_again", "Try again")} onPress={load} style={{ marginTop: 8 }} /></Card>
        : !rows ? <ListSkeleton rows={3} label={$t("app.screens.Payments.loading_payments", "Loading payments")} />
        : !rows.length ? <Card style={{ alignItems: 'center', paddingVertical: vsp(28) }}><Text style={T.h3}>{$t("app.screens.Payments.no_payments_yet", "No payments yet")}</Text>{anyKind ? <Text style={[T.small, { textAlign: 'center' }]}>{$t("app.screens.Payments.when_you_buy_tip_or_subscribe_it_shows_u", "When you buy, tip or subscribe, it shows up here with a receipt.")}</Text> : null}
            <Btn title={plans ? $t("app.screens.Payments.see_the_plans", "See the plans") : $t("app.screens.Payments.see_my_plan", "See my plan")} style={{ marginTop: 14 }} onPress={() => (plans ? navigation.navigate('BackstagePass') : go('plan'))} /></Card>
        : <Card style={ml?.card}>{rows.map(row)}<MoreRows path={ORDERS} first={d} read={r => r?.orders ?? []} row={row} /></Card>}
      {!sells && rows?.some(o => o.kind === 'product') ? <Btn small kind="ghost" icon="download" title={$t("app.screens.Money2.my_purchases", "My purchases")} onPress={() => navigation.navigate('Purchases')} style={{ marginTop: 8, alignSelf: 'flex-start' }} /> : null}
      {rows?.length ? <Card style={{ marginTop: 8, ...(ml?.card ?? {}) }}><Text style={T.small}>{$t("app.screens.Payments.latest", "Latest:")} {rows[0].label}</Text><Steps motionKey="glow.order_status" steps={[$t('app.screens.Payments.st_started', 'Started'), $t('app.screens.Payments.st_paid', 'Paid'), $t('app.screens.Payments.st_done', 'Done')]} reached={wasPaid(phaseOf(rows[0])) ? 2 : 0} style={{ marginTop: 6 }} /></Card> : null}
    </Screen>
  );
}

/** Paid and accepted are two things. */
const waitsFor = (w: 'store' | 'driver' | 'helper' | 'creator') => ({ store: $t('app.screens.Payments.w_store', 'Waiting for the store to accept.'), driver: $t('app.screens.Payments.w_driver', 'Waiting for the driver to accept.'),
  helper: $t('app.screens.Payments.w_helper', 'Waiting for the helper to accept.'), creator: $t('app.screens.Payments.w_creator', 'Waiting for the creator to accept.') })[w];
/** After a plan is paid: which plan is on now and until when. The server's own answer, nothing worked out here. */
function PlanOpened({ navigation }: any) {
  const [s, setS] = useState<{ planName: string; renewsAt: number; status: string } | null>(null);
  useEffect(() => { let here = true; call<any>('GET', '/me/subscription').then(r => { if (here) setS(r?.subscription ?? null); }, () => {}); return () => { here = false; }; }, []);
  if (!s || s.status !== 'active') return null;
  return <Card style={{ marginTop: 12 }}><Text style={T.h3} accessibilityRole="header">{$t('app.screens.Payments.plan_on', '{plan} is on').replace('{plan}', s.planName)}</Text><Text style={T.body}>{$t('app.screens.Payments.plan_until', 'Until {day}. What is in the plan is open now.').replace('{day}', when(s.renewsAt))}</Text><Btn small kind="ghost" title={$t('app.screens.Payments.plan_see', 'See my plan')} onPress={() => navigation.navigate('Subscription')} style={{ marginTop: 8 }} /></Card>;
}
export function PaymentResult({ route, navigation }: any) {
  const skyOn = useSwitch('skyline');      // R190: no green under Skyline (money is the module's blue); OFF = today's green
  const id: string = route?.params?.orderId; const { toast, show } = useToast();
  const [o, setO] = useState<Order | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false); const files = useFiles(show);
  const tries = useRef(0); const [watch, setWatch] = useState(true);      // watch: the page is looking by itself
  const load = useCallback(() => { setErr(null); call<Order>('GET', `/me/orders/${encodeURIComponent(id)}`).then(setO).catch(e => setErr(e.message)); }, [id]);
  usePulled(() => load());
  useEffect(() => { load(); }, [load]);
  // "Check again": the server asks the payment provider where it may, at most every 10 seconds per order; until then the button rests.
  const [rest, setRest] = useState(false); const here = useRef(id); here.current = id;
  useEffect(() => { if (!rest) return; const t = setTimeout(() => setRest(false), 10_000); return () => clearTimeout(t); }, [rest]);
  const check = () => { setRest(true); call<Order>('POST', `/me/orders/${encodeURIComponent(id)}/check`).then(r => { if (here.current === id) setO(r); }).catch(e => show(e?.message ?? 'Something went wrong', 'err')); };
  // While waiting: check again when the person returns from the checkout, and gently every few seconds (max ~2 min).
  useEffect(() => {
    if (o?.status !== 'pending') return;
    const sub = AppState.addEventListener('change', s => { if (s === 'active') load(); });
    const t = setInterval(() => { if (tries.current++ < 24) load(); else setWatch(false); }, 5000);
    return () => { sub.remove(); clearInterval(t); };
  }, [o?.status, load]);
  const retry = async () => {
    setBusy(true);
    try { const r = await call<{ payUrl: string; testMode: boolean }>('POST', `/me/orders/${encodeURIComponent(id)}/retry`); tries.current = 0; setWatch(true); Linking.openURL(r.payUrl); }
    catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  const upiOn = useConfig(c => (c.cfg.features as any).upiIntent === true);   // owner 19 Dec: open the person's own UPI app; OFF by default
  const openUpi = async () => { setBusy(true); try { const r = await call<{ intent: string }>('GET', `/me/orders/${encodeURIComponent(id)}/upi`); tries.current = 0; setWatch(true); await Linking.openURL(r.intent); } catch (e: any) { show(e?.message ?? $t('app.directPay.noapp', 'No UPI app opened. Scan the code with another phone'), 'err'); } finally { setBusy(false); } };
  const allOfIt = useConfig(c => (c.cfg.features as any).transactions === true && (c.cfg.features as any).txLines === true);
  const raji = useConfig(c => sectionOn('RajiAsk', c.cfg.features as any) && (c.cfg.features as any).rajiAsk === true && (c.cfg.features as any).rji === true);
  const proforma = useConfig(c => (c.cfg.features as any).proformaInvoice === true), receiptPdf = useConfig(c => (c.cfg.features as any).invoicePdf === true);
  // The receipt as a file on this phone; before it is paid, the proforma invoice (its link holds for 15 minutes). If it can't be made, the reason stays on the page with Try again.
  const receiptFile = () => files.get(`/me/invoices/${encodeURIComponent(id)}/pdf`, `loopvib-receipt-${id}.pdf`);
  const proformaFile = () => files.run(async () => downloadFile((await call<{ url: string }>('POST', `/me/invoices/${encodeURIComponent(id)}/link`)).url.replace(/^https?:\/\/[^/]+/, ''), `loopvib-proforma-${id}.pdf`));
  if (err) return <Screen><Header title={$t("app.screens.Payments.payment", "Payment")} /><Card><Text style={[T.body, { color: C.danger }]} accessibilityRole="alert">{err}</Text><Btn small kind="ghost" title={$t("app.screens.Payments.try_again", "Try again")} onPress={load} style={{ marginTop: 8 }} /></Card></Screen>;
  if (!o) return <Screen><Header title={$t("app.screens.Payments.payment", "Payment")} /><ActivityIndicator style={{ marginTop: 30 }} accessibilityLabel={$t("app.screens.Payments.loading_payment", "Loading payment")} /></Screen>;
  const ph = phaseOf(o), bad = wentWrong(ph), title = payTitle(ph, $t);
  const names: string[] = navigation.getState?.()?.routeNames ?? [], seeIt = !!o.open && names.includes(o.open.route) && (o.status === 'paid' || o.status === 'pending');
  const again = startsAgain(ph) && !!o.restartRoute && (!names.length || names.includes(o.restartRoute));
  const toPay = ph === 'unpaid' && !!o.direct?.intent;      // our own UPI ID, nothing sent yet: the page only asks to pay
  return (
    <Screen>
      <Header title={$t("app.screens.Payments.payment", "Payment")} sub={toPay ? o.label : undefined} />
      {toast}
      {toPay ? null : <Card style={{ alignItems: 'center', gap: 6, paddingVertical: vsp(24) }}>
        <View accessibilityLiveRegion="polite" style={{ alignItems: 'center', gap: 6 }}>
          {ph === 'checking' || (ph === 'unpaid' && watch) ? <RupeeSpinner motionKey="both.paying" /> : null}
          <PayRing phase={ph} />
          {o.status === 'paid' ? <Stamp motionKey="both.payment_confirmed"><Text style={{ fontSize: vfs(34), color: TONE.paid }} accessibilityElementsHidden>₹<SkyGlyph name="check" off="✓" size={34} /></Text></Stamp> : null}
          <Shake motionKey="both.payment_failed" trigger={bad ? ph : null}>
          <Text style={[T.h2, { textAlign: 'center', color: skyOn && o.status === 'paid' ? C.money : TONE[o.status] }]} accessibilityRole="header">{title}</Text></Shake>
          <Text style={T.h1}>{inr(o.amount)}</Text>
          <Text style={T.small}>{o.label}{o.testMode ? ` · ${$t('app.screens.Payments.test_mode', 'test mode, no real money')}` : ''}</Text>
        </View>
        {o.status === 'paid' && o.open?.waits ? <Text accessibilityLiveRegion="polite" style={[T.body, { textAlign: 'center' }]}>{waitsFor(o.open.waits)}</Text> : null}
        {ph !== 'paid' || o.credits ? <Text style={[T.body, { textAlign: 'center' }]}>{paySay(o, $t, inr)}</Text> : null}
        {o.back?.coming ? <Text accessibilityLiveRegion="polite" style={[T.body, { textAlign: 'center' }]}>{$t('app.screens.Payments.coming', '{amount} is on its way back to you. A bank can take 5 to 7 working days to show it.').replace('{amount}', inr(o.back.coming))}</Text> : null}
      </Card>}
      {o.direct && (toPay || ph === 'utr_refused' || (ph === 'expired' && !!o.direct.late)) ? <View style={toPay ? undefined : { marginTop: 12 }}><DirectPay orderId={id} d={o.direct} said={!toPay} onDone={load} show={show} /></View> : null}
      {o.parts ? <PartsCard parts={o.parts} show={show} onDone={load} /> : null}
      {o.status === 'paid' && o.kind === 'subscription' ? <PlanOpened navigation={navigation} /> : null}
      <View style={{ gap: 8, marginTop: 4 }}>
        {upiOn && o.status === 'pending' && o.canRetry ? <Btn kind="prism" title={$t('app.screens.Payments.open_upi', 'Open my UPI app')} disabled={busy} onPress={openUpi} /> : null}
        {seeIt && !toPay ? <Btn kind={o.status === 'paid' ? 'prism' : 'ghost'} title={$t('app.screens.Payments.see_order', 'See your order')} onPress={() => navigation.navigate(o.open!.route, o.open!.params)} /> : null}
        {o.canRetry ? <Btn title={busy ? $t('app.Payments.opening', 'Opening…') : $t('app.Payments.open_payment_again', 'Open payment again')} disabled={busy} onPress={retry} /> : null}
        {stillOpen(ph) && !toPay ? <Btn kind="ghost" title={rest ? $t("app.screens.Payments.please_wait", "Please wait…") : $t("app.screens.Payments.check_again", "Check again")} disabled={rest} onPress={check} /> : null}
        {o.canRetry && proforma ? <Btn kind="ghost" title={$t("app.screens.Payments.proforma", "Proforma invoice (PDF)")} disabled={files.busy} onPress={proformaFile} /> : null}
        {o.receipt && receiptPdf ? <Btn kind="ghost" title={$t("app.screens.Payments.receipt_pdf", "Open as PDF")} disabled={files.busy} onPress={receiptFile} /> : null}{files.note}
        {again ? <Btn title={$t("app.screens.Payments.try_again", "Try again")} onPress={() => navigation.navigate(o.restartRoute!, o.restartParams ?? undefined)} /> : null}
      </View>
      {o.receipt ? <Slide motionKey="both.receipt" from="top"><Card style={{ marginTop: 12 }}>
        <Text style={T.h3} accessibilityRole="header">{$t("app.screens.Payments.receipt", "Receipt")}</Text>
        {[[$t('app.screens.Payments.r_no', 'Receipt no.'), o.receipt.number], [$t('app.screens.Payments.r_item', 'Item'), o.label], [$t('app.screens.Payments.r_amount', 'Amount paid'), inr(o.receipt.paidTotal)], ...(o.back?.done ? [[$t('app.screens.Payments.r_back', 'Given back'), inr(o.back.done)]] : []), [$t('app.screens.Payments.r_on', 'Paid on'), when(o.paidAt)], ...(o.providerRef ? [[$t('app.screens.Payments.r_ref', 'Payment ref.'), o.providerRef]] : []),
          [$t('app.screens.Payments.r_status', 'Status'), payShort(ph, $t)]].map(([k, v]) => <View key={k} style={{ flexDirection: 'row', justifyContent: 'space-between', paddingVertical: vsp(5) }}><Text style={T.small}>{k}</Text><Text style={[T.body, { flexShrink: 1, textAlign: 'right' }]} selectable>{v}</Text></View>)}
        <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.Payments.this_is_a_payment_receipt_not_a_gst_tax_", "This is a payment receipt, not a GST tax invoice.")}</Text>
      </Card></Slide> : null}
      <Card style={{ marginTop: 12 }}>
        <Text style={T.small}>{$t("app.screens.Payments.reference", "Reference")}</Text><Text style={T.body} selectable>{o.id}</Text>
        <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.Payments.started", "Started")} {when(o.at)}</Text>
        {allOfIt ? <Row icon="text" title={$t('app.screens.Payments.all_details', 'All details of this payment')} sub={$t('app.screens.Payments.all_details_sub', 'Who it went to, its numbers and every step')} onPress={() => navigation.navigate('Transaction', { id: o.id })} /> : null}
        {raji ? <Row icon="spark" title={$t('app.screens.Payments.ask_raji', 'Ask RAJI about this payment')} onPress={() => navigation.navigate('RajiAsk', { text: `${$t('app.screens.Payments.raji_ask', 'What happened with my payment')} ${o.id}?` })} /> : null}
        <Row icon="chat" title={$t('app.screens.Payments.write_us', 'Write to our team')} sub={$t('app.screens.Payments.write_us_sub', 'A person answers here in the app')} onPress={() => navigation.navigate('ContactSupport', { subject: `${$t('app.screens.Payments.payment', 'Payment')} ${o.id}` })} />
        <Row icon="send" title={$t("app.screens.Payments.help_with_this_payment", "Help with this payment")} sub={o.support ?? $t('app.screens.Payments.email_support', 'Email support')} onPress={() => Linking.openURL(`mailto:${o.support ?? 'support@dendo.store'}?subject=${encodeURIComponent(`Payment ${o.id}`)}`)} />
      </Card>
      {o.canCancel || o.direct ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>{o.canCancel ? <CancelPay orderId={id} onDone={load} show={show} /> : null}{o.direct ? <PayProblem orderId={id} show={show} /> : null}</View> : null}
    </Screen>
  );
}
