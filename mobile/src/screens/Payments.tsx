import { vfs, vsp } from '../theme/tokens';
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
import { AccountAccess } from '../components/AccountAccess';
import { CancelPay, DirectPay, PayProblem, type Direct } from '../components/DirectPay';

type Order = { direct?: Direct; canCancel?: boolean; id: string; kind: string; label: string; amount: number; currency: string; status: 'pending' | 'paid' | 'failed' | 'refunded' | 'cancelled' | 'expired';
  testMode: boolean; at: number; paidAt: number | null; canRetry: boolean; restartRoute: string | null; restartParams?: { id: string } | null; providerRef?: string | null; note?: string;
  statusNote?: string | null; receipt?: { number: string; paidTotal: number; isTaxInvoice: boolean } | null; support?: string; /** the page of the same order, and who still has to say yes */ open?: { route: string; params: Record<string, string>; waits: 'store' | 'driver' | 'helper' | 'creator' | null } | null };

const inr = (p: number) => `₹${(p / 100).toLocaleString('en-IN', { minimumFractionDigits: p % 100 ? 2 : 0, maximumFractionDigits: 2 })}`;
const when = (ms?: number | null) => ms ? new Date(ms).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }) + ' IST' : '—';
const TONE: Record<Order['status'], string> = { pending: C.inkSoft, paid: C.money, failed: C.danger, refunded: C.inkSoft, cancelled: C.inkSoft, expired: C.inkSoft };
const WORD: Record<Order['status'], string> = { pending: 'Waiting', paid: 'Paid', failed: 'Failed', refunded: 'Refunded', cancelled: 'Cancelled', expired: 'Expired' };

export { openPaymentResult } from '../lib/payResult';

export const Payments = moneyPage('payments', PaymentsBody);
function PaymentsBody({ navigation }: any) {
  const { go } = useMoneyTab(); const ml = useMoneyLook(); const sells = usePayShown('product'); const planKind = usePayShown('subscription'); const anyKind = usePayShown(PAY_KINDS); const plans = useConfig(s => s.cfg.features.money === true && s.cfg.features.subscriptions === true) && planKind;
  const [rows, setRows] = useState<Order[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { setErr(null); if (!online()) { setErr('You’re offline. Connect and try again.'); return; }
    call<{ orders: Order[] }>('GET', '/me/orders?limit=50').then(r => setRows(r.orders)).catch(e => setErr(e.message)); }, []);
  usePulled(() => load());
  useEffect(() => { load(); }, [load]);
  return (
    <Screen>
      <MoneyHead sub={$t("app.screens.Payments.everything_you_paid_for_on_vibeloop", "Everything you paid for on LoopVib")} right={rows?.length ? <Pop motionKey="glow.cart_badge" trigger={rows.length}><Text style={{ fontWeight: '800', color: C.violet }} accessibilityLabel={`${rows.length} payments`}>{rows.length}</Text></Pop> : undefined} />
      <AccountAccess />
      {err ? <Card><Text style={[T.body, { color: C.danger }]} accessibilityRole="alert">{err}</Text><Btn small kind="ghost" title={$t("app.screens.Payments.try_again", "Try again")} onPress={load} style={{ marginTop: 8 }} /></Card>
        : !rows ? <ListSkeleton rows={3} label={$t("app.screens.Payments.loading_payments", "Loading payments")} />
        : !rows.length ? <Card style={{ alignItems: 'center', paddingVertical: vsp(28) }}><Text style={T.h3}>{$t("app.screens.Payments.no_payments_yet", "No payments yet")}</Text>{anyKind ? <Text style={[T.small, { textAlign: 'center' }]}>{$t("app.screens.Payments.when_you_buy_tip_or_subscribe_it_shows_u", "When you buy, tip or subscribe, it shows up here with a receipt.")}</Text> : null}
            <Btn title={plans ? $t("app.screens.Payments.see_the_plans", "See the plans") : $t("app.screens.Payments.see_my_plan", "See my plan")} style={{ marginTop: 14 }} onPress={() => (plans ? navigation.navigate('BackstagePass') : go('plan'))} /></Card>
        : <Card style={ml?.card}>{rows.map(o => <Row key={o.id} icon={o.status === 'paid' ? 'check' : o.status === 'failed' ? 'close' : 'cash'} title={`${o.label} · ${inr(o.amount)}`}
            sub={`${o.status === 'pending' && !o.canRetry && Date.now() - o.at > 86_400_000 ? 'Not confirmed' : WORD[o.status]}${o.testMode ? ' · test' : ''} · ${when(o.at)}`} onPress={() => navigation.navigate('PaymentResult', { orderId: o.id })} />)}</Card>}
      {!sells && rows?.some(o => o.kind === 'product') ? <Btn small kind="ghost" icon="download" title={$t("app.screens.Money2.my_purchases", "My purchases")} onPress={() => navigation.navigate('Purchases')} style={{ marginTop: 8, alignSelf: 'flex-start' }} /> : null}
      {rows?.length ? <Card style={{ marginTop: 8, ...(ml?.card ?? {}) }}><Text style={T.small}>{$t("app.screens.Payments.latest", "Latest:")} {rows[0].label}</Text><Steps motionKey="glow.order_status" steps={['Started', 'Paid', 'Done']} reached={rows[0].status === 'paid' ? 2 : 0} style={{ marginTop: 6 }} /></Card> : null}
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
  const [o, setO] = useState<Order | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const tries = useRef(0);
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
    const t = setInterval(() => { if (tries.current++ < 24) load(); }, 5000);
    return () => { sub.remove(); clearInterval(t); };
  }, [o?.status, load]);
  const retry = async () => {
    setBusy(true);
    try { const r = await call<{ payUrl: string; testMode: boolean }>('POST', `/me/orders/${encodeURIComponent(id)}/retry`); tries.current = 0; Linking.openURL(r.payUrl); }
    catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  const upiOn = useConfig(c => (c.cfg.features as any).upiIntent === true);   // owner 19 Dec: open the person's own UPI app; OFF by default
  const openUpi = async () => { setBusy(true); try { const r = await call<{ intent: string }>('GET', `/me/orders/${encodeURIComponent(id)}/upi`); tries.current = 0; await Linking.openURL(r.intent); } catch (e: any) { show(e?.message ?? 'No UPI app could open this', 'err'); } finally { setBusy(false); } };
  const raji = useConfig(c => sectionOn('RajiAsk', c.cfg.features as any) && (c.cfg.features as any).rajiAsk === true && (c.cfg.features as any).rji === true);
  const proforma = useConfig(c => (c.cfg.features as any).proformaInvoice === true), receiptPdf = useConfig(c => (c.cfg.features as any).invoicePdf === true);
  const openPdf = async () => { setBusy(true); try { await Linking.openURL((await call<{ url: string }>('POST', `/me/invoices/${encodeURIComponent(id)}/link`)).url); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  if (err) return <Screen><Header title={$t("app.screens.Payments.payment", "Payment")} /><Card><Text style={[T.body, { color: C.danger }]} accessibilityRole="alert">{err}</Text><Btn small kind="ghost" title={$t("app.screens.Payments.try_again", "Try again")} onPress={load} style={{ marginTop: 8 }} /></Card></Screen>;
  if (!o) return <Screen><Header title={$t("app.screens.Payments.payment", "Payment")} /><ActivityIndicator style={{ marginTop: 30 }} accessibilityLabel={$t("app.screens.Payments.loading_payment", "Loading payment")} /></Screen>;
  const unsure = o.status === 'pending' && !o.canRetry && !!o.statusNote && Date.now() - o.at > 86_400_000;   // a day on, nothing is on its way that we know of
  const title = unsure ? 'We couldn’t confirm this payment' : o.status === 'paid' ? $t('app.screens.Payments.successful', 'Payment successful') : o.status === 'pending' ? $t('app.screens.Payments.waiting_bank', 'Waiting for the bank') : o.status === 'failed' ? 'Payment failed' : o.status === 'expired' ? 'Payment expired' : WORD[o.status];
  const names: string[] = navigation.getState?.()?.routeNames ?? [], seeIt = !!o.open && names.includes(o.open.route) && (o.status === 'paid' || o.status === 'pending');
  const toPay = o.status === 'pending' && !!o.direct?.intent && !o.direct.utr;      // our own UPI ID, nothing sent yet: the page only asks to pay
  return (
    <Screen>
      <Header title={$t("app.screens.Payments.payment", "Payment")} sub={toPay ? o.label : undefined} />
      {toast}
      {o.direct && o.status !== 'paid' ? <DirectPay orderId={id} d={o.direct} onDone={load} show={show} /> : null}
      {toPay ? null : <Card style={{ alignItems: 'center', gap: 6, paddingVertical: vsp(24), marginTop: o.direct ? 12 : 0 }}>
        <View accessibilityLiveRegion="polite" style={{ alignItems: 'center', gap: 6 }}>
          {o.status === 'pending' && !unsure ? <RupeeSpinner motionKey="both.paying" /> : null}
          {o.status === 'paid' ? <Stamp motionKey="both.payment_confirmed"><Text style={{ fontSize: vfs(34), color: TONE.paid }} accessibilityElementsHidden>₹<SkyGlyph name="check" off="✓" size={34} /></Text></Stamp> : null}
          <Shake motionKey="both.payment_failed" trigger={o.status === 'failed' || o.status === 'expired' ? o.status : null}>
          <Text style={[T.h2, { color: skyOn && o.status === 'paid' ? C.money : TONE[o.status] }]} accessibilityRole="header">{title}</Text></Shake>
          <Text style={T.h1}>{inr(o.amount)}</Text>
          <Text style={T.small}>{o.label}{o.testMode ? ' · test mode, no real money' : ''}</Text>
        </View>
        {o.status === 'paid' && o.open?.waits ? <Text accessibilityLiveRegion="polite" style={[T.body, { textAlign: 'center' }]}>{waitsFor(o.open.waits)}</Text> : null}
        {o.status === 'pending' && !unsure ? <Text style={[T.body, { textAlign: 'center', fontWeight: '700' }]}>{$t('app.screens.Payments.dont_pay_again', 'Don’t pay again yet. We are still asking the bank.')}</Text> : null}
        {o.status === 'pending' && o.direct ? <Text style={[T.small, { textAlign: 'center' }]}>{$t('app.screens.Payments.own_upi_wait', 'It opens by itself once our team sees the money in the bank. You can close this page.')}</Text> : o.status === 'pending' && o.statusNote ? <Text style={[T.small, { textAlign: 'center' }]}>{o.statusNote}</Text> : o.status === 'pending' ? <Text style={[T.small, { textAlign: 'center' }]}>{$t("app.screens.Payments.waiting_for_the_payment_provider_this_us", "Waiting for the payment provider. This usually takes a few seconds. If you closed the payment page, you can reopen it — you won’t be charged twice.")}</Text> : null}
        {o.status === 'failed' || o.status === 'expired' ? <Text style={[T.small, { textAlign: 'center' }]}>{$t("app.screens.Payments.nothing_was_charged_for_this_attempt_if_", "Nothing was charged for this attempt. If money left your account, it is returned by your bank automatically — or contact support with the reference below.")}</Text> : null}
      </Card>}
      {o.status === 'paid' && o.kind === 'subscription' ? <PlanOpened navigation={navigation} /> : null}
      <View style={{ gap: 8, marginTop: 4 }}>
        {upiOn && o.status === 'pending' && o.canRetry ? <Btn kind="prism" title={$t('app.screens.Payments.open_upi', 'Open my UPI app')} disabled={busy} onPress={openUpi} /> : null}
        {seeIt && !toPay ? <Btn kind={o.status === 'paid' ? 'prism' : 'ghost'} title={$t('app.screens.Payments.see_order', 'See your order')} onPress={() => navigation.navigate(o.open!.route, o.open!.params)} /> : null}
        {o.canRetry ? <Btn title={busy ? $t('app.Payments.opening', 'Opening…') : $t('app.Payments.open_payment_again', 'Open payment again')} disabled={busy} onPress={retry} /> : null}
        {o.status === 'pending' && !toPay ? <Btn kind="ghost" title={rest ? $t("app.screens.Payments.please_wait", "Please wait…") : $t("app.screens.Payments.check_again", "Check again")} disabled={rest} onPress={check} /> : null}
        {o.canRetry && proforma ? <Btn kind="ghost" title={$t("app.screens.Payments.proforma", "Proforma invoice (PDF)")} disabled={busy} onPress={openPdf} /> : null}
        {o.receipt && receiptPdf ? <Btn kind="ghost" title={$t("app.screens.Payments.receipt_pdf", "Open as PDF")} disabled={busy} onPress={openPdf} /> : null}
        {(o.status === 'failed' || o.status === 'expired') && o.restartRoute ? <Btn title={$t("app.screens.Payments.try_again", "Try again")} onPress={() => navigation.navigate(o.restartRoute, o.restartParams ?? undefined)} /> : null}
      </View>
      {o.receipt ? <Slide motionKey="both.receipt" from="top"><Card style={{ marginTop: 12 }}>
        <Text style={T.h3} accessibilityRole="header">{$t("app.screens.Payments.receipt", "Receipt")}</Text>
        {[['Receipt no.', o.receipt.number], ['Item', o.label], ['Amount paid', inr(o.receipt.paidTotal)], ['Paid on', when(o.paidAt)], ...(o.providerRef ? [['Payment ref.', o.providerRef]] : []),
          ['Status', WORD[o.status]]].map(([k, v]) => <View key={k} style={{ flexDirection: 'row', justifyContent: 'space-between', paddingVertical: vsp(5) }}><Text style={T.small}>{k}</Text><Text style={[T.body, { flexShrink: 1, textAlign: 'right' }]} selectable>{v}</Text></View>)}
        <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.Payments.this_is_a_payment_receipt_not_a_gst_tax_", "This is a payment receipt, not a GST tax invoice.")}</Text>
      </Card></Slide> : null}
      <Card style={{ marginTop: 12 }}>
        <Text style={T.small}>{$t("app.screens.Payments.reference", "Reference")}</Text><Text style={T.body} selectable>{o.id}</Text>
        <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.Payments.started", "Started")} {when(o.at)}</Text>
        {raji ? <Row icon="spark" title={$t('app.screens.Payments.ask_raji', 'Ask RAJI about this payment')} onPress={() => navigation.navigate('RajiAsk', { text: `${$t('app.screens.Payments.raji_ask', 'What happened with my payment')} ${o.id}?` })} /> : null}
        <Row icon="chat" title={$t('app.screens.Payments.write_us', 'Write to our team')} sub={$t('app.screens.Payments.write_us_sub', 'A person answers here in the app')} onPress={() => navigation.navigate('ContactSupport', { subject: `${$t('app.screens.Payments.payment', 'Payment')} ${o.id}` })} />
        <Row icon="send" title={$t("app.screens.Payments.help_with_this_payment", "Help with this payment")} sub={o.support ?? $t('app.screens.Payments.email_support', 'Email support')} onPress={() => Linking.openURL(`mailto:${o.support ?? 'support@dendo.store'}?subject=${encodeURIComponent(`Payment ${o.id}`)}`)} />
      </Card>
      {o.canCancel || o.direct ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>{o.canCancel ? <CancelPay orderId={id} onDone={load} show={show} /> : null}{o.direct ? <PayProblem orderId={id} show={show} /> : null}</View> : null}
    </Screen>
  );
}
